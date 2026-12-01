"""Proveedores de LLM (SCRUM-51, SCRUM-129 / anexo §13).

Interfaz común `LLMProvider` con dos implementaciones:

- `GeminiProvider`: Gemini API (por defecto si hay `GEMINI_API_KEY`).
- `DeepSeekProvider`: API de DeepSeek (por defecto si hay `DEEPSEEK_API_KEY`).
- `OllamaProvider`: API HTTP local de Ollama (`OLLAMA_URL`, `OLLAMA_MODEL`), pensada para desarrollo local.

Se elige con `LLM_PROVIDER=deepseek|gemini|ollama|none` (`make_provider`).
Mismo timeout y reintentos limitados en todos.
Cualquier fallo se convierte en `LLMError`; quien llama degrada al modo plantillas, nunca se propaga un stack trace.
"""

from __future__ import annotations

import json
import logging
import time
from abc import ABC, abstractmethod
from typing import Any

import httpx

from .config import Settings

log = logging.getLogger("gpr.llm")

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
RETRY_STATUS = {429, 500, 502, 503, 504}


class LLMError(Exception):
    pass


class LLMProvider(ABC):
    """Contrato que usan chat, report y compare: `generate()` y `close()`."""

    name: str = "llm"
    models: list[str]
    _http: httpx.Client
    # Detalle de la última llamada (mensaje de error del proveedor o finishReason anómalo) para el log.
    _detail: str | None = None

    def close(self) -> None:
        self._http.close()

    @abstractmethod
    def _call(
        self,
        model: str,
        system: str,
        messages: list[dict[str, str]],
        schema: dict[str, Any] | None,
        temperature: float,
        max_tokens: int,
    ) -> tuple[int, str | None]:
        """Una petición al modelo. Devuelve (código HTTP, texto o None)."""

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
        errors: list[str] = []
        # Como mucho 2 intentos por modelo y 2 modelos (principal y alternativo).
        for model in self.models:
            for attempt in range(2):
                self._detail = None
                try:
                    status, text = self._call(model, system, messages, schema, temperature, max_tokens)
                except httpx.HTTPError as exc:
                    errors.append(f"{model}: {type(exc).__name__}")
                    break  # timeout o red: pasar al modelo alternativo, sin repetir la espera
                why = f" ({self._detail})" if self._detail else ""
                if status == 200:
                    if text is None:
                        errors.append(f"{model}: respuesta sin texto{why}")
                        break
                    if schema is None:
                        return text.strip()
                    try:
                        return json.loads(text)
                    except json.JSONDecodeError:
                        errors.append(f"{model}: JSON inválido{why}")
                        break
                errors.append(f"{model}: HTTP {status}{why}")
                if status not in RETRY_STATUS:
                    break  # 400/403/404: no tiene sentido repetir con el mismo modelo
                if attempt == 0:
                    time.sleep(0.8)
        summary = "; ".join(errors) or "sin intentos"
        log.warning("LLM %s no disponible: %s", self.name, summary)
        raise LLMError(summary)


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        if not settings.gemini_api_key:
            raise LLMError("GEMINI_API_KEY no configurada")
        self.models = [m for m in (settings.gemini_model, settings.gemini_fallback_model) if m]
        self._http = httpx.Client(
            timeout=settings.llm_timeout_s,
            headers={"x-goog-api-key": settings.gemini_api_key, "Content-Type": "application/json"},
            transport=transport,
        )

    def _call(self, model, system, messages, schema, temperature, max_tokens):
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
        r = self._http.post(API.format(model=model), json=body)
        try:
            payload = r.json()
        except ValueError:
            payload = {}
        if r.status_code != 200:
            self._detail = _error_message(payload)
            return r.status_code, None
        reason = _finish_reason(payload)
        if reason and reason != "STOP":
            self._detail = f"finishReason={reason}"  # p. ej. MAX_TOKENS: el JSON llega cortado
        return 200, _extract_text(payload)


class OllamaProvider(LLMProvider):
    """Ollama local (`ollama serve` o el servicio `ollama` de docker-compose): POST {OLLAMA_URL}/api/chat."""

    name = "ollama"

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        if not settings.ollama_model:
            raise LLMError("OLLAMA_MODEL no configurado")
        self.models = [settings.ollama_model]
        self._http = httpx.Client(
            base_url=settings.ollama_url.rstrip("/"), timeout=settings.llm_timeout_s, transport=transport
        )

    def _call(self, model, system, messages, schema, temperature, max_tokens):
        body: dict[str, Any] = {
            "model": model,
            "stream": False,
            "messages": [{"role": "system", "content": system}]
            + [
                {"role": "assistant" if m["role"] == "assistant" else "user", "content": m["content"]} for m in messages
            ],
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        if schema:
            body["format"] = schema  # Ollama acepta un JSON Schema como formato de salida
        r = self._http.post("/api/chat", json=body)
        if r.status_code != 200:
            return r.status_code, None
        try:
            text = r.json()["message"]["content"]
        except (KeyError, TypeError, ValueError):
            text = None
        return 200, (text or None)


class DeepSeekProvider(LLMProvider):
    """DeepSeek (API compatible con OpenAI): POST {DEEPSEEK_URL}/chat/completions. Modo sin razonamiento
    (`deepseek-chat`): respuestas rápidas. El JSON se pide con `response_format=json_object` y el esquema va en
    el prompt de sistema (DeepSeek no acepta JSON Schema estricto)."""

    name = "deepseek"

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        if not settings.deepseek_api_key:
            raise LLMError("DEEPSEEK_API_KEY no configurada")
        self.models = [settings.deepseek_model]
        self._http = httpx.Client(
            base_url=settings.deepseek_url.rstrip("/"),
            timeout=settings.llm_timeout_s,
            headers={"Authorization": f"Bearer {settings.deepseek_api_key}", "Content-Type": "application/json"},
            transport=transport,
        )

    def _call(self, model, system, messages, schema, temperature, max_tokens):
        if schema:
            system = (
                f"{system}\n\nResponde SOLO con un objeto JSON válido que cumpla este JSON Schema:\n"
                f"{json.dumps(schema, ensure_ascii=False)}"
            )
        body: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "system", "content": system}]
            + [
                {"role": "assistant" if m["role"] == "assistant" else "user", "content": m["content"]} for m in messages
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if schema:
            body["response_format"] = {"type": "json_object"}
        r = self._http.post("/chat/completions", json=body)
        try:
            payload = r.json()
        except ValueError:
            payload = {}
        if r.status_code != 200:
            self._detail = _error_message(payload)
            return r.status_code, None
        try:
            choice = payload["choices"][0]
            text = choice["message"]["content"]
        except (KeyError, IndexError, TypeError):
            return 200, None
        reason = choice.get("finish_reason")
        if reason and reason != "stop":
            self._detail = f"finish_reason={reason}"
        return 200, (text or None)


# Compatibilidad con el nombre anterior (SCRUM-51).
GeminiClient = GeminiProvider


def provider_name(settings: Settings) -> str:
    """deepseek | gemini | ollama | none. Sin LLM_PROVIDER explícito: deepseek si hay su clave, si no gemini si
    hay clave; si no, none (plantillas)."""
    choice = (settings.llm_provider or "").strip().lower()
    if choice in ("deepseek", "gemini", "ollama", "none"):
        return choice
    if settings.deepseek_api_key:
        return "deepseek"
    return "gemini" if settings.gemini_api_key else "none"


def make_provider(settings: Settings, transport: httpx.BaseTransport | None = None) -> LLMProvider | None:
    """El proveedor configurado, o None (modo plantillas). Nunca lanza."""
    name = provider_name(settings)
    try:
        if name == "deepseek":
            return DeepSeekProvider(settings, transport)
        if name == "gemini":
            return GeminiProvider(settings, transport)
        if name == "ollama":
            return OllamaProvider(settings, transport)
    except LLMError as exc:
        log.warning("LLM desactivado: %s", exc)
    return None


def _error_message(payload: Any) -> str | None:
    try:
        msg = str(payload["error"]["message"])
    except (KeyError, TypeError):
        return None
    return " ".join(msg.split())[:200] or None


def _finish_reason(payload: Any) -> str | None:
    try:
        return payload["candidates"][0].get("finishReason")
    except (KeyError, IndexError, TypeError, AttributeError):
        return None


def _extract_text(payload: dict) -> str | None:
    try:
        parts = payload["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError):
        return None
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    return text or None
