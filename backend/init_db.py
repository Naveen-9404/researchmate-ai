"""
Database initialization and migration runner for ResearchMate AI.

Responsibilities:
1. Ensure PostgreSQL 'vector' extension is enabled.
2. Apply Alembic migrations up to head.
3. Ensure the HNSW index 'idx_paper_chunks_embedding' exists on paper_chunks.embedding.
"""

import asyncio
import logging
from pathlib import Path
from typing import Optional

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("init_db")

HNSW_INDEX_SQL = (
    "CREATE INDEX IF NOT EXISTS idx_paper_chunks_embedding "
    "ON paper_chunks USING hnsw (embedding vector_cosine_ops) "
    "WITH (m = 16, ef_construction = 64)"
)

SYNTHESIS_CACHE_TABLE_SQL = (
    "CREATE TABLE IF NOT EXISTS synthesis_caches ("
    "    id UUID PRIMARY KEY,"
    "    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,"
    "    cache_type VARCHAR(50) NOT NULL,"
    "    cache_key VARCHAR(512) NOT NULL,"
    "    result JSONB NOT NULL,"
    "    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),"
    "    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),"
    "    expires_at TIMESTAMPTZ"
    ")"
)

SYNTHESIS_CACHE_INDEX_SQL = (
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_synthesis_cache_lookup "
    "ON synthesis_caches (workspace_id, cache_type, cache_key)"
)


def get_alembic_config(ini_path: Optional[str] = None) -> Config:
    base_dir = Path(__file__).resolve().parent
    config_file = ini_path or str(base_dir / "alembic.ini")
    alembic_cfg = Config(config_file)
    alembic_cfg.set_main_option("sqlalchemy.url", settings.DATABASE_URL)
    alembic_cfg.set_main_option("script_location", str(base_dir / "migrations"))
    return alembic_cfg


async def ensure_vector_extension() -> None:
    """Ensures the pgvector extension is enabled."""
    try:
        async with engine.begin() as conn:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        logger.info("Verified pgvector extension ('vector').")
    except Exception as exc:
        logger.warning(
            "Could not enable pgvector extension (may not be supported or permissions missing): %s",
            exc,
        )


async def ensure_hnsw_index() -> None:
    """Ensures the HNSW index on paper_chunks.embedding exists."""
    try:
        async with engine.begin() as conn:
            await conn.execute(text(HNSW_INDEX_SQL))
        logger.info("Verified HNSW cosine index ('idx_paper_chunks_embedding').")
    except Exception as exc:
        logger.warning("Could not create HNSW index: %s", exc)


async def ensure_synthesis_cache_table() -> None:
    """Ensures the persistent synthesis_caches table and unique index exist."""
    try:
        async with engine.begin() as conn:
            await conn.execute(text(SYNTHESIS_CACHE_TABLE_SQL))
            await conn.execute(text(SYNTHESIS_CACHE_INDEX_SQL))
        logger.info("Verified persistent synthesis cache table ('synthesis_caches').")
    except Exception as exc:
        logger.warning("Could not ensure synthesis cache table: %s", exc)


async def run_migrations_async(target: str = "head") -> None:
    """Applies Alembic migrations up to the target revision."""
    alembic_cfg = get_alembic_config()
    logger.info("Applying Alembic migrations up to '%s'...", target)
    await asyncio.to_thread(command.upgrade, alembic_cfg, target)
    logger.info("Alembic migrations up to '%s' completed.", target)


async def init_db() -> None:
    """
    Main database initialization sequence:
    1. Verify/create vector extension.
    2. Run Alembic migrations to head.
    3. Ensure HNSW index is present.
    4. Ensure persistent synthesis cache table is present.
    """
    logger.info(
        "Initializing database for %s (environment: %s)...",
        settings.APP_NAME,
        settings.APP_ENV,
    )
    await ensure_vector_extension()
    await run_migrations_async("head")
    await ensure_hnsw_index()
    await ensure_synthesis_cache_table()
    logger.info("Database initialization completed successfully.")


def main() -> None:
    asyncio.run(init_db())


if __name__ == "__main__":
    main()
