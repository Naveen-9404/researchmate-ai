import logging
from pathlib import Path
from typing import Optional
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limiter import limiter
from app.core.security import get_current_user
from app.models.core import Paper, PaperChunk, User, Workspace
from app.schemas.paper import (
    PaperDetailOut,
    PaperOut,
    SearchChunkResult,
    SemanticSearchRequest,
)
from app.services.embeddings import generate_embeddings
from app.services.pdf_processor import chunk_pages, extract_pages_from_pdf
from app.services.synthesis_cache_service import invalidate_workspace_synthesis_cache

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/workspaces/{workspace_id}/papers", tags=["papers"])


async def get_verified_workspace(
    workspace_id: uuid.UUID,
    current_user: User,
    db: AsyncSession,
) -> Workspace:
    result = await db.execute(
        select(Workspace).where(
            Workspace.id == workspace_id,
            Workspace.user_id == current_user.id,
        )
    )
    workspace = result.scalar_one_or_none()
    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found",
        )
    return workspace


@router.post(
    "/upload",
    response_model=PaperDetailOut,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(settings.RATE_LIMIT_UPLOAD)
async def upload_paper(
    request: Request,
    workspace_id: uuid.UUID,
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    authors: Optional[str] = Form(None),
    year: Optional[int] = Form(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)

    # 1. Validate PDF extension and content-type
    filename = file.filename or "uploaded_paper.pdf"
    if not (
        filename.lower().endswith(".pdf")
        or (file.content_type and "pdf" in file.content_type.lower())
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported",
        )

    # 2. Read file with strict size enforcement
    contents = await file.read(settings.MAX_UPLOAD_SIZE_BYTES + 1)
    if len(contents) > settings.MAX_UPLOAD_SIZE_BYTES:
        max_mb = settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)
        raise HTTPException(
            status_code=getattr(
                status,
                "HTTP_413_CONTENT_TOO_LARGE",
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            ),
            detail=f"File exceeds maximum allowed upload size of {max_mb} MB",
        )
    if len(contents) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )

    # 3. Verify PDF magic bytes (%PDF-)
    if not contents.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid PDF file format (missing %PDF- magic header)",
        )

    paper_id = uuid.uuid4()
    paper_title = title.strip() if title and title.strip() else Path(filename).stem
    parsed_authors = (
        [a.strip() for a in authors.split(",") if a.strip()]
        if authors
        else []
    )

    # Save to local filesystem
    workspace_dir = settings.upload_path / str(workspace_id)
    workspace_dir.mkdir(parents=True, exist_ok=True)
    file_path = workspace_dir / f"{paper_id}.pdf"

    try:
        with open(file_path, "wb") as f:
            f.write(contents)
    except Exception as exc:
        logger.error("Failed to write PDF file to disk: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save uploaded file: {exc}",
        )

    # Create initial paper record
    paper = Paper(
        id=paper_id,
        workspace_id=workspace_id,
        title=paper_title,
        authors=parsed_authors,
        year=year,
        source="upload",
        file_path=str(file_path),
        page_count=0,
        status="pending",
    )
    db.add(paper)
    await db.commit()

    try:
        # Extract pages and chunk
        pages = extract_pages_from_pdf(str(file_path))
        chunks = chunk_pages(pages)

        # Generate embeddings
        chunk_contents = [c["content"] for c in chunks]
        embeddings = await generate_embeddings(chunk_contents)

        # Store chunks in database
        chunk_objs = []
        for c, emb in zip(chunks, embeddings):
            chunk_objs.append(
                PaperChunk(
                    id=uuid.uuid4(),
                    paper_id=paper.id,
                    workspace_id=workspace_id,
                    page_number=c["page_number"],
                    chunk_index=c["chunk_index"],
                    content=c["content"],
                    embedding=emb,
                )
            )

        if chunk_objs:
            db.add_all(chunk_objs)

        paper.page_count = len(pages)
        paper.status = "processed"
        await db.commit()
        await db.refresh(paper)

        # Invalidate workspace synthesis caches across workers so newly uploaded paper is evaluated
        await invalidate_workspace_synthesis_cache(db, workspace_id)

        return PaperDetailOut(
            id=paper.id,
            workspace_id=paper.workspace_id,
            title=paper.title,
            authors=paper.authors,
            year=paper.year,
            source=paper.source,
            page_count=paper.page_count,
            status=paper.status,
            created_at=paper.created_at,
            chunk_count=len(chunk_objs),
            structured_summary=paper.structured_summary,
        )

    except Exception as exc:
        logger.error("Processing failed for paper %s: %s", paper_id, exc)
        paper.status = "failed"
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"PDF processing failed: {exc}",
        )


@router.get("/", response_model=list[PaperOut])
async def list_papers(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)
    result = await db.execute(
        select(Paper)
        .where(Paper.workspace_id == workspace_id)
        .order_by(Paper.created_at.desc())
    )
    papers = result.scalars().all()
    return [PaperOut.model_validate(p) for p in papers]


@router.get("/{paper_id}", response_model=PaperDetailOut)
async def get_paper(
    workspace_id: uuid.UUID,
    paper_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)
    result = await db.execute(
        select(Paper).where(
            Paper.id == paper_id,
            Paper.workspace_id == workspace_id,
        )
    )
    paper = result.scalar_one_or_none()
    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Paper not found",
        )

    count_result = await db.execute(
        select(func.count(PaperChunk.id)).where(PaperChunk.paper_id == paper_id)
    )
    chunk_count = count_result.scalar_one()

    return PaperDetailOut(
        id=paper.id,
        workspace_id=paper.workspace_id,
        title=paper.title,
        authors=paper.authors,
        year=paper.year,
        source=paper.source,
        page_count=paper.page_count,
        status=paper.status,
        created_at=paper.created_at,
        chunk_count=chunk_count,
        structured_summary=paper.structured_summary,
    )


@router.delete("/{paper_id}", status_code=status.HTTP_200_OK)
async def delete_paper(
    workspace_id: uuid.UUID,
    paper_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)
    result = await db.execute(
        select(Paper).where(
            Paper.id == paper_id,
            Paper.workspace_id == workspace_id,
        )
    )
    paper = result.scalar_one_or_none()
    if not paper:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Paper not found",
        )

    # Remove local file if present
    if paper.file_path:
        local_path = Path(paper.file_path)
        if local_path.exists():
            try:
                local_path.unlink()
            except Exception as exc:
                logger.warning("Could not delete file %s: %s", local_path, exc)

    await db.delete(paper)
    await db.commit()

    # Invalidate workspace synthesis caches across workers so deleted paper is removed
    await invalidate_workspace_synthesis_cache(db, workspace_id)

    return {
        "status": "deleted",
        "message": "Paper and chunks deleted successfully",
        "id": str(paper_id),
    }


@router.post("/search", response_model=list[SearchChunkResult])
async def search_papers(
    workspace_id: uuid.UUID,
    data: SemanticSearchRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)

    # Embed query
    query_embeddings = await generate_embeddings([data.query])
    if not query_embeddings:
        return []
    query_embedding = query_embeddings[0]

    # pgvector cosine distance calculation: 1 - cosine_distance gives cosine similarity
    distance_expr = PaperChunk.embedding.cosine_distance(query_embedding)
    similarity_expr = 1 - distance_expr

    stmt = (
        select(
            PaperChunk.id.label("chunk_id"),
            PaperChunk.paper_id.label("paper_id"),
            Paper.title.label("paper_title"),
            PaperChunk.page_number.label("page_number"),
            PaperChunk.chunk_index.label("chunk_index"),
            PaperChunk.content.label("content"),
            similarity_expr.label("similarity_score"),
        )
        .join(Paper, Paper.id == PaperChunk.paper_id)
        .where(PaperChunk.workspace_id == workspace_id)
    )

    if data.paper_ids:
        stmt = stmt.where(PaperChunk.paper_id.in_(data.paper_ids))

    stmt = stmt.order_by(distance_expr.asc()).limit(data.top_k)

    rows = (await db.execute(stmt)).all()

    return [
        SearchChunkResult(
            chunk_id=row.chunk_id,
            paper_id=row.paper_id,
            paper_title=row.paper_title,
            page_number=row.page_number,
            chunk_index=row.chunk_index,
            content=row.content,
            similarity_score=float(row.similarity_score),
        )
        for row in rows
    ]
