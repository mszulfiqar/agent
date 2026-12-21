"""Shared asynchronous PostgreSQL connection and query helpers.

The connection is created lazily from DATABASE_URL. Neon connections use TLS.
Business-specific SQL belongs in modules such as customers.py and booking.py.
"""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import asyncpg
from dotenv import load_dotenv

_pool: asyncpg.Pool | None = None


def _get_database_url() -> str:
    """Load and return the database URL from the local environment."""
    load_dotenv(".env.local")
    load_dotenv()

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is not set. Add your Neon connection string to .env.local."
        )

    # asyncpg uses the ssl argument rather than libpq's sslmode URL parameter.
    parts = urlsplit(database_url)
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.lower() != "sslmode"
    ]
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
    )


async def get_db_pool() -> asyncpg.Pool:
    """Return the shared connection pool, creating it on the first call."""
    global _pool

    if _pool is None:
        _pool = await asyncpg.create_pool(
            dsn=_get_database_url(),
            ssl="require",
            min_size=1,
            max_size=10,
            command_timeout=30,
        )

    return _pool


async def fetch_one(query: str, *args: Any) -> asyncpg.Record | None:
    """Fetch one row, or None when the query returns no rows."""
    pool = await get_db_pool()
    async with pool.acquire() as connection:
        return await connection.fetchrow(query, *args)


async def fetch_all(query: str, *args: Any) -> list[asyncpg.Record]:
    """Fetch all rows returned by a query."""
    pool = await get_db_pool()
    async with pool.acquire() as connection:
        return await connection.fetch(query, *args)


async def execute(query: str, *args: Any) -> str:
    """Execute a query that does not need to return rows."""
    pool = await get_db_pool()
    async with pool.acquire() as connection:
        return await connection.execute(query, *args)


async def execute_returning(query: str, *args: Any) -> asyncpg.Record | None:
    """Execute an INSERT/UPDATE/DELETE query with RETURNING and fetch its row."""
    pool = await get_db_pool()
    async with pool.acquire() as connection:
        return await connection.fetchrow(query, *args)


async def close_db_pool() -> None:
    """Close the shared pool cleanly, for application shutdown."""
    global _pool

    if _pool is not None:
        await _pool.close()
        _pool = None


__all__ = [
    "close_db_pool",
    "execute",
    "execute_returning",
    "fetch_all",
    "fetch_one",
    "get_db_pool",
]
