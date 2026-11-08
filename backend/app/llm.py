"""Cliente mínimo de la Gemini API (SCRUM-51): un único proveedor, clave en variables de entorno,
timeout y reintentos limitados. Cualquier fallo se convierte en `LLMError`; quien llama decide cómo
degradar (el chat responde sin LLM), nunca se propaga un stack trace al cliente."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

import httpx

from .config import Settings

log = logging.getLogger("gpr.llm")

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
RETRY_STATUS = {429, 500, 502, 503, 504}


class LLMError(Exception):
    pass


class GeminiClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        if not settings.gemini_api_key:
            raise LLMError("GEMINI_API_KEY no configurada")
        self.models = [m for m in (settings.gemini_model, settings.gemini_fallback_model) if m]
        self._http = httpx.Client(
            timeout=settings.llm_timeout_s,
            headers={"x-goog-api-key": settings.gemini_api_key, "Content-Type": "application/json"},
            transport=transport,
        )

    def close(self) -> None:
        self._http.close()

    def generate(
        self,
        system: str,
        messages: list[dict[str, str]],
        *,
        schema: dict[str, Any] | None = None,
        temperature: float = 0.3,
        max_tokens: int = 1024,
    ) -> str | dict:
        """Devuelve texto o, si se pasa `schema`, el JSON ya parseado. `messages`: [{role, content}],
        con role "user" o "assistant"."""
        body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [
                {"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                for m in messages
            ],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
                # Sin "razonamiento" largo: más rápido y no consume el presupuesto de tokens de la respuesta.
                "thinkingConfig": {"thinkingLevel": "minimal"},
            },
        }
        if schema:
            body["generationConfig"] |= {"responseMimeType": "application/json", "responseSchema": schema}

        errors: list[str] = []
        # Como mucho 2 intentos por modelo y 2 modelos (principal y alternativo).
        for model in self.models:
            for attempt in range(2):
                try:
                    r = self._http.post(API.format(model=model), json=body)
                except httpx.HTTPError as exc:
                    errors.append(f"{model}: {type(exc).__name__}")
                    break  # timeout o red: pasar al modelo alternativo, sin repetir la espera
                if r.status_code == 200:
                    text = _extract_text(r.json())
                    if text is None:
                        errors.append(f"{model}: respuesta sin texto")
                        break
                    if schema is None:
                        return text.strip()
                    try:
                        return json.loads(text)
                    except json.JSONDecodeError:
                        errors.append(f"{model}: JSON inválido")
                        break
                errors.append(f"{model}: HTTP {r.status_code}")
                if r.status_code not in RETRY_STATUS:
                    break  # 400/403/404: no tiene sentido repetir con el mismo modelo
                if attempt == 0:
                    time.sleep(0.8)
        summary = "; ".join(errors) or "sin intentos"
        log.warning("Gemini no disponible: %s", summary)
        raise LLMError(summary)


def _extract_text(payload: dict) -> str | None:
    try:
        parts = payload["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError):
        return None
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    return text or None
