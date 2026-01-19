"""Admin audit log CRUD operations."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.core.models.db_models import AdminAuditLog
from typing import Optional, List, Dict, Any
from datetime import datetime


class AdminAuditStore:
    """Manage admin audit logs in database."""

    @staticmethod
    async def log_action(
        db: AsyncSession,
        action: str,
        admin_user_id: str,
        target_user_id: Optional[str] = None,
        target_server_id: Optional[str] = None,
        reason: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> AdminAuditLog:
        """Log an admin action."""
        log = AdminAuditLog(
            action=action,
            admin_user_id=admin_user_id,
            target_user_id=target_user_id,
            target_server_id=target_server_id,
            reason=reason,
            audit_metadata=metadata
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
        admin_user_id: Optional[str] = None,
        target_user_id: Optional[str] = None,
        target_server_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> List[AdminAuditLog]:
        """Get admin audit logs with optional filters."""
        query = select(AdminAuditLog)

        # Apply filters
        if action:
            query = query.where(AdminAuditLog.action == action)
        if admin_user_id:
            query = query.where(AdminAuditLog.admin_user_id == admin_user_id)
        if target_user_id:
            query = query.where(AdminAuditLog.target_user_id == target_user_id)
        if target_server_id:
            query = query.where(AdminAuditLog.target_server_id == target_server_id)
        if start_date:
            query = query.where(AdminAuditLog.timestamp >= start_date)
        if end_date:
            query = query.where(AdminAuditLog.timestamp <= end_date)

        result = await db.execute(
            query
            .order_by(AdminAuditLog.timestamp.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_mcp_access_logs(
        db: AsyncSession,
        limit: int = 100,
        offset: int = 0,
        user_id: Optional[str] = None,
        server_id: Optional[str] = None
    ) -> List[AdminAuditLog]:
        """Get MCP access grant/revoke logs."""
        query = select(AdminAuditLog).where(
            AdminAuditLog.action.in_(['GRANT_MCP_ACCESS', 'REVOKE_MCP_ACCESS'])
        )

        if user_id:
            query = query.where(AdminAuditLog.target_user_id == user_id)
        if server_id:
            query = query.where(AdminAuditLog.target_server_id == server_id)

        result = await db.execute(
            query
            .order_by(AdminAuditLog.timestamp.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    @staticmethod
    async def count_logs(
        db: AsyncSession,
        action: Optional[str] = None,
        admin_user_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> int:
        """Count admin audit logs with optional filters."""
        from sqlalchemy import func

        query = select(func.count(AdminAuditLog.id))

        if action:
            query = query.where(AdminAuditLog.action == action)
        if admin_user_id:
            query = query.where(AdminAuditLog.admin_user_id == admin_user_id)
        if start_date:
            query = query.where(AdminAuditLog.timestamp >= start_date)
        if end_date:
            query = query.where(AdminAuditLog.timestamp <= end_date)

        result = await db.execute(query)
        return result.scalar_one()
