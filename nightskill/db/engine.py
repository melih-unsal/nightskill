"""Async SQLAlchemy engine and schema bootstrap."""

from __future__ import annotations

import asyncio
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from nightskill.config import get_settings
from nightskill.db.tables import metadata

_engines: dict[tuple[str, int], AsyncEngine] = {}


def get_engine(url: str | None = None) -> AsyncEngine:
    """One engine per (url, event loop): asyncpg/psycopg pools are loop bound."""
    url = url or get_settings().database_url
    try:
        loop_id = id(asyncio.get_running_loop())
    except RuntimeError:
        loop_id = 0
    key = (url, loop_id)
    if key not in _engines:
        _engines[key] = create_async_engine(url, pool_size=10, max_overflow=10, pool_pre_ping=True)
    return _engines[key]


async def init_db(url: str | None = None) -> None:
    engine = get_engine(url)
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(metadata.create_all)
        await conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_memory_l2_embedding ON memory_l2 "
                "USING hnsw (embedding vector_cosine_ops)"
            )
        )
        # Columns added after the first release (create_all does not alter existing tables).
        await conn.execute(text("ALTER TABLE task_groups ADD COLUMN IF NOT EXISTS targets JSONB NOT NULL DEFAULT '[]'::jsonb"))
        await conn.execute(text("ALTER TABLE app_states ADD COLUMN IF NOT EXISTS structure JSONB NOT NULL DEFAULT '{}'::jsonb"))
        await conn.execute(text("ALTER TABLE app_capabilities ADD COLUMN IF NOT EXISTS checked BOOLEAN NOT NULL DEFAULT false"))
        await conn.execute(text("ALTER TABLE app_todo ADD COLUMN IF NOT EXISTS route JSONB NOT NULL DEFAULT '[]'::jsonb"))
    from nightskill.memory.l2 import adopt_cross_app_items  # late import: memory modules import this one

    await adopt_cross_app_items()


def checkpointer_dsn(url: str | None = None) -> str:
    """LangGraph's Postgres checkpointer wants a plain libpq DSN."""
    url = url or get_settings().database_url
    return url.replace("postgresql+psycopg://", "postgresql://")


def row(r: Any) -> dict[str, Any]:
    return dict(r._mapping)
