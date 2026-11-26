import pytest
from pathlib import Path
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from alembic.config import Config
from alembic.script import ScriptDirectory
from app.core.config import settings
from app.core.database import Base, engine, get_db
from app.models.core import PaperChunk, User, Workspace, Paper, EvaluationRun
from init_db import ensure_hnsw_index, ensure_vector_extension, get_alembic_config, init_db


def test_alembic_configuration_and_migrations_metadata():
    """Verify Alembic configuration and migration script files."""
    base_dir = Path(__file__).resolve().parent.parent
    ini_path = base_dir / "alembic.ini"
    assert ini_path.exists(), "alembic.ini must exist in backend root"

    cfg = get_alembic_config(str(ini_path))
    assert cfg.get_main_option("script_location") is not None

    script = ScriptDirectory.from_config(cfg)
    revisions = [rev.revision for rev in script.walk_revisions()]
    assert "0001_baseline_schema" in revisions
    assert "0002_add_hnsw_index" in revisions

    head_rev = script.get_current_head()
    assert head_rev == "0002_add_hnsw_index"


def test_sqlalchemy_models_metadata():
    """Verify all expected models and tables are registered on Base.metadata."""
    table_names = set(Base.metadata.tables.keys())
    expected_tables = {"users", "workspaces", "papers", "paper_chunks", "evaluation_runs"}
    assert expected_tables.issubset(table_names)


def test_paper_chunk_model_hnsw_index_declaration():
    """Verify PaperChunk model declares the HNSW index on embedding."""
    table = Base.metadata.tables["paper_chunks"]
    hnsw_index = next(
        (idx for idx in table.indexes if idx.name == "idx_paper_chunks_embedding"),
        None,
    )
    assert hnsw_index is not None, "idx_paper_chunks_embedding must be declared on PaperChunk"
    assert hnsw_index.dialect_options["postgresql"]["using"] == "hnsw"
    assert hnsw_index.dialect_options["postgresql"]["with"] == {
        "m": 16,
        "ef_construction": 64,
    }
    assert hnsw_index.dialect_options["postgresql"]["ops"] == {
        "embedding": "vector_cosine_ops"
    }


@pytest.mark.asyncio
async def test_database_pgvector_and_hnsw_index_live():
    """Verify that PostgreSQL has the vector extension and HNSW index deployed."""
    async with engine.connect() as conn:
        # 1. Check pgvector extension
        res_ext = await conn.execute(
            text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
        )
        assert res_ext.scalar() == "vector", "PostgreSQL 'vector' extension must be installed"

        # 2. Check HNSW index on paper_chunks
        res_idx = await conn.execute(
            text(
                "SELECT indexname, indexdef FROM pg_indexes "
                "WHERE tablename = 'paper_chunks' AND indexname = 'idx_paper_chunks_embedding'"
            )
        )
        row = res_idx.fetchone()
        assert row is not None, "Index 'idx_paper_chunks_embedding' must exist in PostgreSQL"
        indexname, indexdef = row
        assert indexname == "idx_paper_chunks_embedding"
        assert "USING hnsw" in indexdef
        assert "vector_cosine_ops" in indexdef
        assert "m='16'" in indexdef or "m = '16'" in indexdef or "m=16" in indexdef or "m = 16" in indexdef
        assert (
            "ef_construction='64'" in indexdef
            or "ef_construction = '64'" in indexdef
            or "ef_construction=64" in indexdef
            or "ef_construction = 64" in indexdef
        )


@pytest.mark.asyncio
async def test_init_db_idempotency():
    """Verify that running init_db multiple times is completely idempotent and safe."""
    await ensure_vector_extension()
    await ensure_hnsw_index()
    # Run full init sequence a second time
    await init_db()


@pytest.mark.asyncio
async def test_vector_cosine_similarity_query():
    """Verify cosine distance query (<=>) works against pgvector with HNSW index."""
    test_vec = "[" + ",".join(["0.01"] * 1536) + "]"
    query = text(
        f"SELECT id, content, (embedding <=> '{test_vec}'::vector) as distance "
        f"FROM paper_chunks WHERE embedding IS NOT NULL "
        f"ORDER BY embedding <=> '{test_vec}'::vector LIMIT 5"
    )
    async with engine.connect() as conn:
        result = await conn.execute(query)
        rows = result.fetchall()
        assert isinstance(rows, list)
