"""Analytics store for usage statistics aggregation."""
import logging
from datetime import datetime, timedelta
from typing import List, Optional
from sqlalchemy import func, and_, or_, select, distinct
from sqlalchemy.ext.asyncio import AsyncSession

from llm_chatbot_backend.core.models.db_models import (
    User,
    Session,
    Message,
)
from llm_chatbot_backend.core.models.analytics_models import (
    TokenUsageStats,
    CostStats,
    UserUsageStats,
    SystemUsageStats,
    DailyUsageStats,
    UsageTrendStats,
    TopUsersStats,
)
from llm_chatbot_backend.core.enums.transport_types import SessionStatus

logger = logging.getLogger(__name__)


class AnalyticsStore:
    """Analytics database operations."""

    @staticmethod
    async def get_user_usage_stats(
        db: AsyncSession,
        user_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Optional[UserUsageStats]:
        """Get usage statistics for a specific user."""
        # Default to last 30 days if no dates provided
        if end_date is None:
            end_date = datetime.utcnow()
        if start_date is None:
            start_date = end_date - timedelta(days=30)

        # Get user
        user_result = await db.execute(select(User).where(User.id == user_id))
        user = user_result.scalar_one_or_none()
        if not user:
            return None

        # Get session stats
        session_query = select(Session).where(
            and_(
                Session.user_id == user_id,
                Session.created_at >= start_date,
                Session.created_at <= end_date,
            )
        )
        session_result = await db.execute(session_query)
        sessions = session_result.scalars().all()

        total_sessions = len(sessions)
        active_sessions = sum(1 for s in sessions if s.status == SessionStatus.ACTIVE)

        # Get token and cost stats from sessions
        total_tokens = sum(s.total_tokens or 0 for s in sessions)
        total_cost = sum(s.total_cost or 0.0 for s in sessions)

        # Get message count
        message_count_query = select(func.count(Message.id)).where(
            and_(
                Message.session_id.in_([s.id for s in sessions]) if sessions else False,
                Message.created_at >= start_date,
                Message.created_at <= end_date,
            )
        )
        message_result = await db.execute(message_count_query)
        total_messages = message_result.scalar() or 0

        # Estimate token breakdown (60% prompt, 40% completion - rough approximation)
        prompt_tokens = int(total_tokens * 0.6)
        completion_tokens = int(total_tokens * 0.4)

        # Estimate cost breakdown (similar ratio)
        prompt_cost = total_cost * 0.6
        completion_cost = total_cost * 0.4

        return UserUsageStats(
            user_id=user.id,
            username=user.username,
            total_sessions=total_sessions,
            active_sessions=active_sessions,
            total_messages=total_messages,
            token_usage=TokenUsageStats(
                total_tokens=total_tokens,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            ),
            cost_stats=CostStats(
                total_cost=total_cost,
                prompt_cost=prompt_cost,
                completion_cost=completion_cost,
            ),
            period_start=start_date,
            period_end=end_date,
        )

    @staticmethod
    async def get_system_usage_stats(
        db: AsyncSession,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> SystemUsageStats:
        """Get system-wide usage statistics."""
        # Default to last 30 days if no dates provided
        if end_date is None:
            end_date = datetime.utcnow()
        if start_date is None:
            start_date = end_date - timedelta(days=30)

        # Get total users
        total_users_result = await db.execute(select(func.count(User.id)))
        total_users = total_users_result.scalar() or 0

        # Get sessions in period
        session_query = select(Session).where(
            and_(
                Session.created_at >= start_date,
                Session.created_at <= end_date,
            )
        )
        session_result = await db.execute(session_query)
        sessions = session_result.scalars().all()

        total_sessions = len(sessions)
        active_sessions = sum(1 for s in sessions if s.status == SessionStatus.ACTIVE)

        # Get active users (users with sessions in period)
        active_users_query = select(func.count(distinct(Session.user_id))).where(
            and_(
                Session.created_at >= start_date,
                Session.created_at <= end_date,
            )
        )
        active_users_result = await db.execute(active_users_query)
        active_users = active_users_result.scalar() or 0

        # Get message count
        message_count_query = select(func.count(Message.id)).where(
            and_(
                Message.session_id.in_([s.id for s in sessions]) if sessions else False,
                Message.created_at >= start_date,
                Message.created_at <= end_date,
            )
        )
        message_result = await db.execute(message_count_query)
        total_messages = message_result.scalar() or 0

        # Get token and cost stats
        total_tokens = sum(s.total_tokens or 0 for s in sessions)
        total_cost = sum(s.total_cost or 0.0 for s in sessions)

        # Estimate token breakdown
        prompt_tokens = int(total_tokens * 0.6)
        completion_tokens = int(total_tokens * 0.4)

        # Estimate cost breakdown
        prompt_cost = total_cost * 0.6
        completion_cost = total_cost * 0.4

        return SystemUsageStats(
            total_users=total_users,
            active_users=active_users,
            total_sessions=total_sessions,
            active_sessions=active_sessions,
            total_messages=total_messages,
            token_usage=TokenUsageStats(
                total_tokens=total_tokens,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            ),
            cost_stats=CostStats(
                total_cost=total_cost,
                prompt_cost=prompt_cost,
                completion_cost=completion_cost,
            ),
            period_start=start_date,
            period_end=end_date,
        )

    @staticmethod
    async def get_daily_usage_trends(
        db: AsyncSession,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> UsageTrendStats:
        """Get daily usage trends over time."""
        # Default to last 30 days if no dates provided
        if end_date is None:
            end_date = datetime.utcnow()
        if start_date is None:
            start_date = end_date - timedelta(days=30)

        # Generate list of dates
        date_list = []
        current_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
        while current_date <= end_date:
            date_list.append(current_date)
            current_date += timedelta(days=1)

        # Get stats for each day
        daily_stats = []
        for date in date_list:
            day_start = date
            day_end = date + timedelta(days=1)

            # Get sessions for this day
            session_query = select(Session).where(
                and_(
                    Session.created_at >= day_start,
                    Session.created_at < day_end,
                )
            )
            session_result = await db.execute(session_query)
            sessions = session_result.scalars().all()

            # Get unique users for this day
            unique_users_query = select(func.count(distinct(Session.user_id))).where(
                and_(
                    Session.created_at >= day_start,
                    Session.created_at < day_end,
                )
            )
            unique_users_result = await db.execute(unique_users_query)
            unique_users = unique_users_result.scalar() or 0

            # Get message count for this day
            message_count_query = select(func.count(Message.id)).where(
                and_(
                    Message.created_at >= day_start,
                    Message.created_at < day_end,
                )
            )
            message_result = await db.execute(message_count_query)
            total_messages = message_result.scalar() or 0

            # Calculate token and cost stats
            total_tokens = sum(s.total_tokens or 0 for s in sessions)
            total_cost = sum(s.total_cost or 0.0 for s in sessions)

            daily_stats.append(
                DailyUsageStats(
                    date=date,
                    total_messages=total_messages,
                    total_sessions=len(sessions),
                    unique_users=unique_users,
                    token_usage=TokenUsageStats(
                        total_tokens=total_tokens,
                        prompt_tokens=int(total_tokens * 0.6),
                        completion_tokens=int(total_tokens * 0.4),
                    ),
                    cost_stats=CostStats(
                        total_cost=total_cost,
                        prompt_cost=total_cost * 0.6,
                        completion_cost=total_cost * 0.4,
                    ),
                )
            )

        return UsageTrendStats(
            daily_stats=daily_stats,
            period_start=start_date,
            period_end=end_date,
        )

    @staticmethod
    async def get_top_users(
        db: AsyncSession,
        limit: int = 10,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> TopUsersStats:
        """Get top users by various metrics."""
        # Default to last 30 days if no dates provided
        if end_date is None:
            end_date = datetime.utcnow()
        if start_date is None:
            start_date = end_date - timedelta(days=30)

        # Get all users with activity in period
        users_query = select(User).where(
            User.id.in_(
                select(distinct(Session.user_id)).where(
                    and_(
                        Session.created_at >= start_date,
                        Session.created_at <= end_date,
                    )
                )
            )
        )
        users_result = await db.execute(users_query)
        users = users_result.scalars().all()

        # Get stats for each user
        user_stats_list = []
        for user in users:
            stats = await AnalyticsStore.get_user_usage_stats(
                db, user.id, start_date, end_date
            )
            if stats:
                user_stats_list.append(stats)

        # Sort by different metrics
        top_by_messages = sorted(
            user_stats_list, key=lambda x: x.total_messages, reverse=True
        )[:limit]

        top_by_tokens = sorted(
            user_stats_list, key=lambda x: x.token_usage.total_tokens, reverse=True
        )[:limit]

        top_by_cost = sorted(
            user_stats_list, key=lambda x: x.cost_stats.total_cost, reverse=True
        )[:limit]

        return TopUsersStats(
            top_by_messages=top_by_messages,
            top_by_tokens=top_by_tokens,
            top_by_cost=top_by_cost,
            period_start=start_date,
            period_end=end_date,
        )
