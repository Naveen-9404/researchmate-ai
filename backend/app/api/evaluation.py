import logging
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.core import EvaluationRun, User, Workspace
from app.schemas.evaluation import EvaluationRunOut, RunEvaluationRequest
from app.services.evaluation_service import run_workspace_evaluation

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/workspaces/{workspace_id}/evaluation", tags=["evaluation"]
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


@router.post(
    "/run",
    response_model=EvaluationRunOut,
    status_code=status.HTTP_201_CREATED,
)
async def run_evaluation(
    workspace_id: uuid.UUID,
    data: RunEvaluationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)

    try:
        eval_run = await run_workspace_evaluation(
            db=db,
            workspace_id=workspace_id,
            run_name=data.run_name,
            test_cases=[tc.model_dump() for tc in data.test_cases],
            manual_baseline_minutes_per_paper=data.manual_baseline_minutes_per_paper,
            baseline_tool_metrics=data.baseline_tool_metrics,
        )
        return EvaluationRunOut.model_validate(eval_run)
    except Exception as exc:
        logger.error("Evaluation run execution failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Benchmark evaluation failed: {exc}",
        )


@router.get(
    "/runs",
    response_model=list[EvaluationRunOut],
    status_code=status.HTTP_200_OK,
)
async def list_evaluation_runs(
    workspace_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)

    result = await db.execute(
        select(EvaluationRun)
        .where(EvaluationRun.workspace_id == workspace_id)
        .order_by(EvaluationRun.created_at.desc())
    )
    runs = result.scalars().all()
    return [EvaluationRunOut.model_validate(r) for r in runs]


@router.get(
    "/runs/{run_id}",
    response_model=EvaluationRunOut,
    status_code=status.HTTP_200_OK,
)
async def get_evaluation_run(
    workspace_id: uuid.UUID,
    run_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await get_verified_workspace(workspace_id, current_user, db)

    result = await db.execute(
        select(EvaluationRun).where(
            EvaluationRun.id == run_id,
            EvaluationRun.workspace_id == workspace_id,
        )
    )
    eval_run = result.scalar_one_or_none()
    if not eval_run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evaluation run not found",
        )

    return EvaluationRunOut.model_validate(eval_run)
