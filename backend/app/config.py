"""Configuración por entorno (SCRUM-57). Todo sale de variables de entorno (o de `.env` en local):
ningún secreto en el código."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["local", "dev", "prod", "test"] = "local"
    database_url: str | None = Field(default=None, description="Postgres (Supabase): solo backend y scripts")
    # Orígenes permitidos por CORS, separados por comas. En Dev/Prod: solo la URL del frontend en Vercel.
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    db_pool_min: int = 1
    db_pool_max: int = 5
    # LLM (SCRUM-51): un único proveedor, Gemini API. Sin clave, /chat responde sin LLM (modo "lexical").
    gemini_api_key: str | None = Field(default=None, repr=False)
    gemini_model: str = "gemini-3.5-flash"
    gemini_fallback_model: str | None = "gemini-3.5-flash-lite"  # si el principal está saturado (429/503)
    llm_timeout_s: float = 20.0
    # SCRUM-129: proveedor del LLM. Vacío = gemini si hay GEMINI_API_KEY; si no, none (modo plantillas).
    llm_provider: Literal["deepseek", "gemini", "ollama", "none", ""] = ""
    # DeepSeek (API compatible con OpenAI). Con clave y sin LLM_PROVIDER explícito, es el proveedor por defecto.
    deepseek_api_key: str | None = Field(default=None, repr=False)
    deepseek_model: str = "deepseek-chat"
    deepseek_url: str = "https://api.deepseek.com"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"
    # Embeddings (SCRUM-43/45): modelo local con ONNX Runtime. Si no está descargado o se desactiva,
    # la búsqueda y el recomendador funcionan solo con la parte léxica.
    embeddings_enabled: bool = True
    embedding_threads: int = 1

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v):
        return [o.strip() for o in v.split(",") if o.strip()] if isinstance(v, str) else v


@lru_cache
def get_settings() -> Settings:
    return Settings()
