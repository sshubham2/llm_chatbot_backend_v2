"""System audit log CRUD operations."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.core.models.db_models import SystemAuditLog
from typing import Optional, List
from datetime import datetime


class SystemAuditStore:
    """Manage system audit logs in database."""

    @staticmethod
    async def log_action(
        db: AsyncSession,
        action: str,
        performed_by: str,
        user_id: Optional[str] = None,
        username: Optional[str] = None,
        reason: Optional[str] = None,
        source: str = "console"
    ) -> SystemAuditLog:
        """Log a system-level action."""
        log = SystemAuditLog(
            action=action,
            user_id=user_id,
            username=username,
            performed_by=performed_by,
            reason=reason,
            source=source
        )
        db.add(log)
        await db.flush()
        await db.refresh(log)
        return log

    @staticmethod
    async def get_logs(
        db: AsyncSession,
        limit: int = 100,
        offset: int = 0,
        action: Optional[str] = None,
        user_id: Optional[str] = None,
        performed_by: Optional[str] = None,
        source: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> List[SystemAuditLog]:
        """Get system audit logs with optional filters."""
        query = select(SystemAuditLog)

        # Apply filters
        if action:
            query = query.where(SystemAuditLog.action == action)
        if user_id:
            query = query.where(SystemAuditLog.user_id == user_id)
        if performed_by:
            query = query.where(SystemAuditLog.performed_by == performed_by)
        if source:
            query = query.where(SystemAuditLog.source == source)
        if start_date:
            query = query.where(SystemAuditLog.timestamp >= start_date)
        if end_date:
            query = query.where(SystemAuditLog.timestamp <= end_date)

        result = await db.execute(
            query
            .order_by(SystemAuditLog.timestamp.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_admin_role_logs(
        db: AsyncSession,
        limit: int = 100,
        offset: int = 0,
        user_id: Optional[str] = None
    ) -> List[SystemAuditLog]:
        """Get admin role grant/revoke logs."""
        query = select(SystemAuditLog).where(
            SystemAuditLog.action.in_(['GRANT_ADMIN', 'REVOKE_ADMIN'])
        )

        if user_id:
            query = query.where(SystemAuditLog.user_id == user_id)

        result = await db.execute(
            query
            .order_by(SystemAuditLog.timestamp.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    @staticmethod
    async def count_logs(
        db: AsyncSession,
        action: Optional[str] = None,
        source: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> int:
        """Count system audit logs with optional filters."""
        from sqlalchemy import func

        query = select(func.count(SystemAuditLog.id))

        if action:
            query = query.where(SystemAuditLog.action == action)
        if source:
            query = query.where(SystemAuditLog.source == source)
        if start_date:
            query = query.where(SystemAuditLog.timestamp >= start_date)
        if end_date:
            query = query.where(SystemAuditLog.timestamp <= end_date)

        result = await db.execute(query)
        return result.scalar_one()
