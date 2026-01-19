"""Analytics API endpoints for usage statistics."""
import logging
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from llm_chatbot_backend.core.models.db_models import User
from llm_chatbot_backend.core.models.analytics_models import (
    UserUsageStats,
    SystemUsageStats,
    UsageTrendStats,
    TopUsersStats,
)
from llm_chatbot_backend.chat.storage.analytics_store import AnalyticsStore
from llm_chatbot_backend.api.dependencies.auth_deps import get_current_user, get_db
from llm_chatbot_backend.api.dependencies.admin_deps import require_admin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/my-usage", response_model=UserUsageStats)
async def get_my_usage_stats(
    days: int = Query(30, ge=1, le=365, description="Number of days to look back"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Get usage statistics for the current authenticated user.

    **Authentication**: Requires valid API key

    **Parameters**:
    - `days`: Number of days to look back (1-365, default: 30)

    **Returns**: User usage statistics including:
    - Total sessions and messages
    - Token usage breakdown
    - Cost statistics
    """
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days)

    stats = await AnalyticsStore.get_user_usage_stats(
        db, current_user.id, start_date, end_date
    )

    if not stats:
        raise HTTPException(status_code=404, detail="No usage data found")

    return stats


@router.get("/user/{user_id}", response_model=UserUsageStats)
async def get_user_usage_stats(
    user_id: str,
    days: int = Query(30, ge=1, le=365, description="Number of days to look back"),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Get usage statistics for a specific user.

    **Authentication**: Admin only

    **Parameters**:
    - `user_id`: User ID to get stats for
    - `days`: Number of days to look back (1-365, default: 30)

    **Returns**: User usage statistics
    """
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days)

    stats = await AnalyticsStore.get_user_usage_stats(
        db, user_id, start_date, end_date
    )

    if not stats:
        raise HTTPException(status_code=404, detail="User not found or no usage data")

    return stats


@router.get("/system", response_model=SystemUsageStats)
async def get_system_usage_stats(
    days: int = Query(30, ge=1, le=365, description="Number of days to look back"),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Get system-wide usage statistics.

    **Authentication**: Admin only

    **Parameters**:
    - `days`: Number of days to look back (1-365, default: 30)

    **Returns**: System-wide statistics including:
    - Total and active users
    - Total sessions and messages
    - Token usage and costs
    """
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days)

    stats = await AnalyticsStore.get_system_usage_stats(db, start_date, end_date)

    return stats


@router.get("/trends/daily", response_model=UsageTrendStats)
async def get_daily_usage_trends(
    days: int = Query(30, ge=1, le=365, description="Number of days to look back"),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Get daily usage trends over time.

    **Authentication**: Admin only

    **Parameters**:
    - `days`: Number of days to look back (1-365, default: 30)

    **Returns**: Daily statistics showing trends in:
    - Messages per day
    - Active users per day
    - Token usage per day
    - Costs per day
    """
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days)

    trends = await AnalyticsStore.get_daily_usage_trends(db, start_date, end_date)

    return trends


@router.get("/top-users", response_model=TopUsersStats)
async def get_top_users(
    limit: int = Query(10, ge=1, le=100, description="Number of top users to return"),
    days: int = Query(30, ge=1, le=365, description="Number of days to look back"),
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Get top users by various metrics.

    **Authentication**: Admin only

    **Parameters**:
    - `limit`: Number of top users to return (1-100, default: 10)
    - `days`: Number of days to look back (1-365, default: 30)

    **Returns**: Top users ranked by:
    - Most messages sent
    - Most tokens used
    - Highest costs incurred
    """
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=days)

    top_users = await AnalyticsStore.get_top_users(db, limit, start_date, end_date)

    return top_users
