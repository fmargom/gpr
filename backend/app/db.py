"""Pool de conexiones a PostgreSQL (abierto en el arranque de la app, cerrado al parar)."""

from __future__ import annotations

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import Settings


class DatabaseUnavailable(Exception):
    pass


def make_pool(settings: Settings) -> ConnectionPool | None:
    if not settings.database_url:
        return None
    return ConnectionPool(
        settings.database_url,
        min_size=settings.db_pool_min,
        max_size=settings.db_pool_max,
        kwargs={"row_factory": dict_row, "options": "-c search_path=public,extensions"},
        open=False,
        timeout=10,
    )
