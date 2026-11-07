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
        for f in ("create_schema.sql", "search.sql", "rls.sql", "seed.sql"):
            conn.execute((ROOT / "db" / f).read_text(encoding="utf-8"))
    return database_url
