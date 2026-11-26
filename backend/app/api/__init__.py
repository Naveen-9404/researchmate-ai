from fastapi import APIRouter

from app.api.analysis import router as analysis_router
from app.api.auth import router as auth_router
from app.api.discovery import router as discovery_router
from app.api.evaluation import router as evaluation_router
from app.api.papers import router as papers_router
from app.api.workspaces import router as workspaces_router

api_router = APIRouter()
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(
    workspaces_router, prefix="/workspaces", tags=["workspaces"]
)
api_router.include_router(papers_router)
api_router.include_router(analysis_router)
api_router.include_router(discovery_router)
api_router.include_router(evaluation_router)
