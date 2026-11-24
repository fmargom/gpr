"""Fixtures comunes.

Los tests marcados `db` necesitan PostgreSQL con pgvector en TEST_DATABASE_URL, p.ej.:

    docker run -d --name gpr-pg -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=gpr -p 55433:5432 pgvector/pgvector:pg16
    TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:55433/gpr uv run pytest

Sin esa variable, se saltan. ¡No apuntar nunca a la base de datos de Supabase!
"""

from __future__ import annotations

import os
from pathlib import Path

import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"


def fixture(path: str) -> str:
    return (FIXTURES / path).read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def database_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL no definida")
    return url


@pytest.fixture(scope="session")
def seeded_db(database_url: str) -> str:
    """BD de test limpia: esquema + funciones de búsqueda + seed sintético."""
    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute("DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;")
        for f in ("create_schema.sql", "search.sql", "rls.sql", "stats.sql", "seed.sql"):
            conn.execute((ROOT / "db" / f).read_text(encoding="utf-8"))
    return database_url


AXES = [
    r"intelig|aprendiz|machine|mineria|vision|robot",
    r"agua|hidr|clima|hidri",
    r"material",
    r"movilidad|transporte|motor",
    r"genom|bioinf",
    r"econom|digital|comercio",
    r"quantum|cuant|magnet",
    r"neuro|cognit|salud|health",
    r"patrimonio|histor|arte",
    r"python",
]


class FakeEmbedder:
    """Sustituye al modelo ONNX en los tests: un eje por tema (palabras clave), vectores normalizados de 384
    dimensiones. Dos textos del mismo tema tienen coseno 1; de temas distintos, 0."""

    def encode(self, texts, kind="passage", batch_size=32):
        import re
        import unicodedata

        import numpy as np

        out = np.zeros((len(texts), 384), dtype=np.float32)
        for i, text in enumerate(texts):
            t = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
            for axis, pattern in enumerate(AXES):
                out[i, axis] = len(re.findall(pattern, t))
            if not out[i].any():
                out[i, 383] = 1.0
            out[i] /= np.linalg.norm(out[i])
        return out

    def encode_query(self, text):
        return self.encode([text], kind="query")[0].tolist()


@pytest.fixture(scope="session")
def embedded_db(seeded_db: str) -> str:
    """BD de test con embeddings sintéticos (FakeEmbedder) en líneas y grupos."""
    from pipeline.embed import embed

    with psycopg.connect(seeded_db) as conn:
        embed(conn, embedder=FakeEmbedder())
    return seeded_db
