import logging
import uuid
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limiter import limiter
from app.core.security import get_current_user
from app.models.core import User, Workspace
from app.schemas.analysis import (
    PaperComparisonRequest,
    PaperComparisonResponse,
    RAGAnswerResponse,
    RAGQuestionRequest,
    StructuredExtractionOut,
)
from app.services.rag_service import (
    answer_question_with_citations,
    compare_papers,
    extract_structured_paper_summary,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["analysis"])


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
    "/ask",
    response_model=RAGAnswerResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit(settings.RATE_LIMIT_RAG)
async def ask_question(
    request: Request,
    workspace_id: uuid.UUID,
    data: RAGQuestionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)

    try:
        result = await answer_question_with_citations(
            db=db,
            workspace_id=workspace_id,
            question=data.question,
            top_k=data.top_k,
            paper_ids=data.paper_ids,
        )
        return RAGAnswerResponse(**result)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("RAG Q&A failed: %s", exc, exc_info=True)
        err_msg = str(exc)
        if "429" in err_msg or "rate limit" in err_msg.lower() or "exhausted" in err_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="RAG Question Answering rate limit reached. The AI provider is busy; please wait a few seconds before trying again.",
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"RAG question answering failed: {err_msg}",
        )


@router.post(
    "/papers/{paper_id}/extract-summary",
    response_model=StructuredExtractionOut,
    status_code=status.HTTP_200_OK,
)
@limiter.limit(settings.RATE_LIMIT_RAG)
async def extract_paper_summary(
    request: Request,
    workspace_id: uuid.UUID,
    paper_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)

    try:
        summary_result = await extract_structured_paper_summary(
            db=db,
            workspace_id=workspace_id,
            paper_id=paper_id,
        )
        return StructuredExtractionOut(**summary_result)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    except Exception as exc:
        logger.error(
            "Structured summary extraction failed for paper %s (workspace %s): %s",
            paper_id,
            workspace_id,
            exc,
            exc_info=True,
        )
        error_str = str(exc)
        # Avoid misleading "Error code: 404" from upstream LLM models leaking as an ambiguous route 404
        if "404" in error_str and ("model" in error_str.lower() or "not found" in error_str.lower()):
            clean_msg = "Upstream AI model is currently unavailable or deprecated. Please verify LLM configuration."
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=clean_msg,
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Structured summary extraction failed: {error_str}",
        )


@router.post(
    "/compare-papers",
    response_model=PaperComparisonResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit(settings.RATE_LIMIT_RAG)
async def compare_multiple_papers(
    request: Request,
    workspace_id: uuid.UUID,
    data: PaperComparisonRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)

    unique_ids = list(dict.fromkeys(data.paper_ids))
    if len(unique_ids) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least 2 distinct paper IDs must be provided for comparison.",
        )

    try:
        comparison_result = await compare_papers(
            db=db,
            workspace_id=workspace_id,
            paper_ids=unique_ids,
        )
        return PaperComparisonResponse(**comparison_result)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        logger.error("Paper comparison failed: %s", exc, exc_info=True)
        err_msg = str(exc)
        if "429" in err_msg or "rate limit" in err_msg.lower() or "exhausted" in err_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Paper comparison rate limit reached. The AI provider is busy; please wait a few seconds before trying again.",
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Paper comparison failed: {err_msg}",
        )
