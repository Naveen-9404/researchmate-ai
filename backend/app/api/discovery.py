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
from app.schemas.discovery import (
    DiscoverySearchRequest,
    DiscoverySearchResponse,
    GapAnalysisRequest,
    GapAnalysisResponse,
    ImportDiscoveredPaperRequest,
)
from app.schemas.paper import PaperOut
from app.services.discovery_service import (
    discover_related_papers,
    import_discovered_paper,
)
from app.services.gap_analysis_service import (
    clear_gap_analysis_cache,
    identify_research_gaps_and_future_scope,
)
from app.services.synthesis_cache_service import invalidate_workspace_synthesis_cache

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/workspaces/{workspace_id}/discovery", tags=["discovery"]
)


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


@router.post("/search", response_model=DiscoverySearchResponse)
@limiter.limit(settings.RATE_LIMIT_RAG)
async def search_openalex_papers(
    request: Request,
    workspace_id: uuid.UUID,
    data: DiscoverySearchRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)
    try:
        results = await discover_related_papers(
            db=db,
            workspace_id=workspace_id,
            query=data.query,
            limit=data.limit,
        )
        return DiscoverySearchResponse(**results)
    except Exception as exc:
        logger.error("Paper discovery failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"OpenAlex paper discovery failed: {exc}",
        )


@router.post(
    "/import",
    response_model=PaperOut,
    status_code=status.HTTP_201_CREATED,
)
async def import_paper(
    workspace_id: uuid.UUID,
    data: ImportDiscoveredPaperRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)
    try:
        paper = await import_discovered_paper(
            db=db,
            workspace_id=workspace_id,
            paper_data=data.model_dump(),
        )
        # Invalidate gap analysis & comparison cache across workers so newly imported paper is evaluated
        await invalidate_workspace_synthesis_cache(db, workspace_id)
        return PaperOut.model_validate(paper)
    except Exception as exc:
        logger.error("Paper import failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Paper import failed: {exc}",
        )


@router.post("/gaps", response_model=GapAnalysisResponse)
@limiter.limit(settings.RATE_LIMIT_RAG)
async def analyze_research_gaps(
    request: Request,
    workspace_id: uuid.UUID,
    data: GapAnalysisRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)
    try:
        analysis = await identify_research_gaps_and_future_scope(
            db=db,
            workspace_id=workspace_id,
            paper_ids=data.paper_ids,
            force_refresh=data.force_refresh,
        )
        return GapAnalysisResponse(**analysis)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        logger.error("Gap analysis failed: %s", exc, exc_info=True)
        err_msg = str(exc)
        if "429" in err_msg or "rate limit" in err_msg.lower() or "exhausted" in err_msg.lower() or "quota" in err_msg.lower():
            retry_after = getattr(exc, "retry_after", 15.0) or 15.0
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "message": "AI provider quota limit reached (HTTP 429). The upstream language model is temporarily rate-limited.",
                    "source": "upstream_llm_quota",
                    "retry_after_seconds": int(retry_after),
                    "suggestion": f"The upstream AI provider is temporarily rate-limited. Please wait ~{int(retry_after)} seconds before retrying. Successful syntheses will be served from cache.",
                },
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Research gap analysis failed: {err_msg}",
        )
