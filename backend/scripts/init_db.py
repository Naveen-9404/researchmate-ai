import asyncio
import sys
from pathlib import Path

# Ensure backend directory is in sys.path
backend_path = Path(__file__).resolve().parent.parent
if str(backend_path) not in sys.path:
    sys.path.insert(0, str(backend_path))

from sqlalchemy import text
from app.core.database import Base, engine
from app.models import EvaluationRun, Paper, PaperChunk, User, Workspace  # noqa: F401


async def init_database():
    print("Connecting to database...")
    async with engine.begin() as conn:
        print("Enabling pgvector extension if not exists...")
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))

        print("Creating all tables defined in Base.metadata...")
        await conn.run_sync(Base.metadata.create_all)

    async with engine.connect() as conn:
        ext_result = await conn.execute(
            text("SELECT extname, extversion FROM pg_extension WHERE extname = 'vector';")
        )
        vector_ext = ext_result.fetchone()
        if vector_ext:
            print(f"pgvector extension is ACTIVE (version {vector_ext[1]}).")
        else:
            print("Warning: pgvector extension not found in pg_extension!")

        tables_result = await conn.execute(
            text(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY table_name;"
            )
        )
        tables = [row[0] for row in tables_result.fetchall()]
        print(f"Created tables in 'public' schema: {tables}")

    await engine.dispose()
    print("Database initialization and verification completed successfully.")


if __name__ == "__main__":
    asyncio.run(init_database())
