from datetime import datetime, timedelta, timezone
import inspect
import json
import logging
from typing import Any, Optional
import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import SynthesisCache

logger = logging.getLogger(__name__)


async def get_cached_synthesis(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    cache_type: str,
    cache_key: str,
) -> Optional[dict[str, Any]]:
    """
    Retrieves a cached synthesis result (gap analysis or paper comparison) from PostgreSQL.
    Returns None if not cached, expired, or on database error.
    """
    try:
        stmt = select(SynthesisCache).where(
            SynthesisCache.workspace_id == workspace_id,
            SynthesisCache.cache_type == cache_type,
            SynthesisCache.cache_key == cache_key,
        )
        res = await db.execute(stmt)
        entry = res.scalar_one_or_none()

        # Guard against mock return values in unit tests that aren't actual model instances
        if not isinstance(entry, SynthesisCache):
            return None

        # Check expiration if configured
        if entry.expires_at is not None:
            now_utc = datetime.now(timezone.utc)
            # Ensure timezone-aware comparison
            exp = entry.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if now_utc > exp:
                logger.debug(
                    "Cached %s entry for workspace %s has expired.",
                    cache_type,
                    workspace_id,
                )
                return None

        logger.info(
            "Found persistent DB cache hit for %s (workspace: %s, key: %s)",
            cache_type,
            workspace_id,
            cache_key[:30],
        )
        return dict(entry.result)
    except Exception as exc:
        logger.debug(
            "Could not query persistent synthesis cache (workspace %s, %s): %s",
            workspace_id,
            cache_type,
            exc,
        )
        return None


async def set_cached_synthesis(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    cache_type: str,
    cache_key: str,
    result: dict[str, Any],
    ttl_seconds: float = 900.0,
) -> None:
    """
    Persists a computed synthesis result into PostgreSQL so all Gunicorn workers
    share the pre-warmed cache across server restarts.
    """
    try:
        now_utc = datetime.now(timezone.utc)
        expires_at = now_utc + timedelta(seconds=ttl_seconds)

        stmt = select(SynthesisCache).where(
            SynthesisCache.workspace_id == workspace_id,
            SynthesisCache.cache_type == cache_type,
            SynthesisCache.cache_key == cache_key,
        )
        res = await db.execute(stmt)
        existing = res.scalar_one_or_none()

        if isinstance(existing, SynthesisCache):
            existing.result = result
            existing.updated_at = now_utc
            existing.expires_at = expires_at
        else:
            entry = SynthesisCache(
                id=uuid.uuid4(),
                workspace_id=workspace_id,
                cache_type=cache_type,
                cache_key=cache_key,
                result=result,
                created_at=now_utc,
                updated_at=now_utc,
                expires_at=expires_at,
            )
            add_res = db.add(entry)
            if inspect.isawaitable(add_res):
                await add_res

        await db.commit()
        logger.info(
            "Persisted %s result into DB cache for workspace %s (key: %s, ttl: %ds)",
            cache_type,
            workspace_id,
            cache_key[:30],
            int(ttl_seconds),
        )
    except Exception as exc:
        # Cache write failures must never crash user-facing analysis
        logger.warning(
            "Failed to write to persistent synthesis cache (workspace %s, %s): %s",
            workspace_id,
            cache_type,
            exc,
        )
        try:
            await db.rollback()
        except Exception:
            pass


async def invalidate_workspace_synthesis_cache(
    db: AsyncSession,
    workspace_id: uuid.UUID,
    cache_type: Optional[str] = None,
) -> None:
    """
    Deletes persistent synthesis caches in PostgreSQL for a workspace when papers are added or deleted.
    Also clears in-memory caches across services.
    """
    # 1. Clear in-memory caches
    try:
        from app.services.gap_analysis_service import clear_gap_analysis_cache
        from app.services.rag_service import clear_compare_papers_cache

        clear_gap_analysis_cache(workspace_id)
        clear_compare_papers_cache(workspace_id)
    except Exception as mem_exc:
        logger.debug("In-memory cache invalidation notice: %s", mem_exc)

    # 2. Clear persistent DB cache
    try:
        stmt = delete(SynthesisCache).where(SynthesisCache.workspace_id == workspace_id)
        if cache_type:
            stmt = stmt.where(SynthesisCache.cache_type == cache_type)
        await db.execute(stmt)
        await db.commit()
        logger.info(
            "Invalidated persistent DB synthesis cache for workspace %s (type: %s)",
            workspace_id,
            cache_type or "all",
        )
    except Exception as db_exc:
        logger.warning(
            "Failed to invalidate persistent DB synthesis cache for workspace %s: %s",
            workspace_id,
            db_exc,
        )
        try:
            await db.rollback()
        except Exception:
            pass
