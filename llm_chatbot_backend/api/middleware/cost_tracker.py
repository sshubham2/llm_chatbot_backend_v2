"""Cost-based throttling middleware."""
import logging
from datetime import datetime, timedelta
from typing import Dict, Optional
from fastapi import Request, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from llm_chatbot_backend.core.models.db_models import Message, Session as ChatSession, User
from config.settings import get_settings

logger = logging.getLogger(__name__)


class CostTracker:
    """Track and enforce cost-based rate limits."""

    def __init__(self):
        self.settings = get_settings()
        self.cost_config = self.settings.rate_limits.get("cost_limits", {})

    async def get_user_daily_cost(
        self,
        db: AsyncSession,
        user_id: str
    ) -> float:
        """
        Get total cost for user in the last 24 hours.

        Args:
            db: Database session
            user_id: User ID

        Returns:
            Total cost in USD
        """
        # Calculate 24 hours ago
        yesterday = datetime.utcnow() - timedelta(days=1)

        # Sum costs from messages in the last 24 hours
        result = await db.execute(
            select(func.sum(Message.cost))
            .join(ChatSession, Message.session_id == ChatSession.id)
            .where(
                ChatSession.user_id == user_id,
                Message.created_at >= yesterday
            )
        )

        total_cost = result.scalar_one() or 0.0
        return float(total_cost)

    async def get_user_monthly_cost(
        self,
        db: AsyncSession,
        user_id: str
    ) -> float:
        """
        Get total cost for user in the last 30 days.

        Args:
            db: Database session
            user_id: User ID

        Returns:
            Total cost in USD
        """
        # Calculate 30 days ago
        month_ago = datetime.utcnow() - timedelta(days=30)

        # Sum costs from messages in the last 30 days
        result = await db.execute(
            select(func.sum(Message.cost))
            .join(ChatSession, Message.session_id == ChatSession.id)
            .where(
                ChatSession.user_id == user_id,
                Message.created_at >= month_ago
            )
        )

        total_cost = result.scalar_one() or 0.0
        return float(total_cost)

    async def get_global_daily_cost(self, db: AsyncSession) -> float:
        """
        Get total cost across all users in the last 24 hours.

        Args:
            db: Database session

        Returns:
            Total cost in USD
        """
        yesterday = datetime.utcnow() - timedelta(days=1)

        result = await db.execute(
            select(func.sum(Message.cost))
            .where(Message.created_at >= yesterday)
        )

        total_cost = result.scalar_one() or 0.0
        return float(total_cost)

    async def check_user_cost_limit(
        self,
        db: AsyncSession,
        user: User
    ) -> Dict[str, any]:
        """
        Check if user has exceeded cost limits.

        Args:
            db: Database session
            user: User object

        Returns:
            Dict with status and cost information

        Raises:
            HTTPException: If cost limit exceeded and action is "block"
        """
        if not self.cost_config.get("enabled", True):
            return {"allowed": True, "daily_cost": 0.0, "monthly_cost": 0.0}

        # Get user costs
        daily_cost = await self.get_user_daily_cost(db, user.id)
        monthly_cost = await self.get_user_monthly_cost(db, user.id)

        # Get limits
        daily_limit = self.cost_config.get("per_user_daily", 10.0)
        monthly_limit = self.cost_config.get("per_user_monthly", 200.0)
        warning_threshold = self.cost_config.get("warning_threshold", 80) / 100.0

        # Check if exceeded
        daily_exceeded = daily_cost >= daily_limit
        monthly_exceeded = monthly_cost >= monthly_limit

        # Check if approaching limit (warning)
        daily_warning = daily_cost >= (daily_limit * warning_threshold)
        monthly_warning = monthly_cost >= (monthly_limit * warning_threshold)

        result = {
            "allowed": not (daily_exceeded or monthly_exceeded),
            "daily_cost": daily_cost,
            "monthly_cost": monthly_cost,
            "daily_limit": daily_limit,
            "monthly_limit": monthly_limit,
            "daily_exceeded": daily_exceeded,
            "monthly_exceeded": monthly_exceeded,
            "daily_warning": daily_warning,
            "monthly_warning": monthly_warning,
            "daily_remaining": max(0, daily_limit - daily_cost),
            "monthly_remaining": max(0, monthly_limit - monthly_cost)
        }

        # Block if exceeded and action is "block"
        if (daily_exceeded or monthly_exceeded) and self.cost_config.get("action") == "block":
            limit_type = "daily" if daily_exceeded else "monthly"
            raise HTTPException(
                status_code=429,
                detail={
                    "error": "Cost limit exceeded",
                    "limit_type": limit_type,
                    "cost": daily_cost if daily_exceeded else monthly_cost,
                    "limit": daily_limit if daily_exceeded else monthly_limit,
                    "message": f"You have exceeded your {limit_type} cost limit of ${daily_limit if daily_exceeded else monthly_limit:.2f}. Current usage: ${daily_cost if daily_exceeded else monthly_cost:.2f}"
                }
            )

        # Log warnings
        if daily_warning and not daily_exceeded:
            logger.warning(
                f"User {user.username} approaching daily cost limit: "
                f"${daily_cost:.2f} / ${daily_limit:.2f}"
            )

        if monthly_warning and not monthly_exceeded:
            logger.warning(
                f"User {user.username} approaching monthly cost limit: "
                f"${monthly_cost:.2f} / ${monthly_limit:.2f}"
            )

        return result

    async def check_global_cost_limit(self, db: AsyncSession) -> Dict[str, any]:
        """
        Check global cost limit across all users.

        Args:
            db: Database session

        Returns:
            Dict with status and cost information

        Raises:
            HTTPException: If global cost limit exceeded
        """
        if not self.cost_config.get("enabled", True):
            return {"allowed": True, "daily_cost": 0.0}

        daily_cost = await self.get_global_daily_cost(db)
        daily_limit = self.cost_config.get("global_daily", 500.0)

        exceeded = daily_cost >= daily_limit

        result = {
            "allowed": not exceeded,
            "daily_cost": daily_cost,
            "daily_limit": daily_limit,
            "daily_exceeded": exceeded,
            "daily_remaining": max(0, daily_limit - daily_cost)
        }

        if exceeded and self.cost_config.get("action") == "block":
            raise HTTPException(
                status_code=429,
                detail={
                    "error": "Global cost limit exceeded",
                    "cost": daily_cost,
                    "limit": daily_limit,
                    "message": f"System has exceeded global daily cost limit of ${daily_limit:.2f}. Please try again tomorrow."
                }
            )

        return result


# Global cost tracker instance
_cost_tracker: Optional[CostTracker] = None


def get_cost_tracker() -> CostTracker:
    """Get the global cost tracker instance."""
    global _cost_tracker
    if _cost_tracker is None:
        _cost_tracker = CostTracker()
    return _cost_tracker
