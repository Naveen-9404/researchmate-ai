from contextlib import asynccontextmanager
import logging
import re
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import api_router
from app.core.config import settings
from app.core.database import get_db
from app.core.http_client import close_shared_clients
from app.core.rate_limiter import limiter

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure local upload directory exists safely on startup
    try:
        settings.upload_path.mkdir(parents=True, exist_ok=True)
        logger.info("Upload directory initialized at: %s", settings.upload_path)
    except Exception as exc:
        logger.warning("Could not pre-create upload directory: %s", exc)

    try:
        from init_db import ensure_synthesis_cache_table
        await ensure_synthesis_cache_table()
    except Exception as exc:
        logger.debug("Startup cache table verification: %s", exc)
    yield
    await close_shared_clients()


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)


def _attach_cors_headers_if_allowed(request: Request, headers: dict) -> dict:
    origin = request.headers.get("origin")
    allowed = settings.cors_origins_list
    is_allowed = False
    if origin:
        if origin in allowed or "*" in allowed:
            is_allowed = True
        elif re.match(r"^https://.*\.vercel\.app$", origin):
            is_allowed = True
    if is_allowed and origin:
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"
        headers["Access-Control-Allow-Methods"] = "*"
        headers["Access-Control-Allow-Headers"] = "*"
    return headers


def custom_rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded):
    response = _rate_limit_exceeded_handler(request, exc)
    resp_headers = _attach_cors_headers_if_allowed(request, dict(response.headers))
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={
            "detail": f"Rate limit exceeded: {exc.detail}. Please slow down your requests.",
            "source": "slowapi_client_rate_limit",
            "limit": str(exc.detail),
        },
        headers=resp_headers,
    )


@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException):
    headers = dict(exc.headers or {})
    _attach_cors_headers_if_allowed(request, headers)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=headers,
    )


@app.exception_handler(Exception)
async def custom_unhandled_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception on %s %s: %s", request.method, request.url.path, exc, exc_info=True)
    headers = {}
    _attach_cors_headers_if_allowed(request, headers)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error. Please try again later."},
        headers=headers,
    )


app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, custom_rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=r"^https://.*\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=86400,
)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(text("SELECT 1"))
        result.scalar()
        db_status = "connected"
    except Exception as exc:
        logger.error("Database health check probe failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "unhealthy",
                "app": settings.APP_NAME,
                "database": "disconnected",
                "error": str(exc),
            },
        )

    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database": db_status,
    }
