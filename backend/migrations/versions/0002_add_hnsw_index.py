"""add pgvector hnsw index on paper_chunks

Revision ID: 0002_add_hnsw_index
Revises: 0001_baseline_schema
Create Date: 2026-11-25 12:05:00.000000

"""
from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_add_hnsw_index"
down_revision: Union[str, Sequence[str], None] = "0001_baseline_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create HNSW index on paper_chunks.embedding using cosine distance ops
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_paper_chunks_embedding "
        "ON paper_chunks USING hnsw (embedding vector_cosine_ops) "
        "WITH (m = 16, ef_construction = 64)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS idx_paper_chunks_embedding")
