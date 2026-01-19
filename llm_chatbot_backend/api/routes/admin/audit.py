"""Admin audit log viewing endpoints."""
import logging
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.api.dependencies.admin_deps import require_admin
from llm_chatbot_backend.api.dependencies.auth_deps import get_db
from llm_chatbot_backend.core.models.db_models import User
from llm_chatbot_backend.chat.storage.admin_audit_store import AdminAuditStore
from llm_chatbot_backend.chat.storage.system_audit_store import SystemAuditStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/audit", tags=["admin-audit"])


# Response models
class AdminAuditLogEntry(BaseModel):
    """Admin audit log entry."""
    id: str
    timestamp: datetime
    action: str
    admin_username: str
    target_username: Optional[str] = None
    target_server_id: Optional[str] = None
    reason: Optional[str] = None


class SystemAuditLogEntry(BaseModel):
    """System audit log entry."""
    id: str
    timestamp: datetime
    action: str
    username: Optional[str] = None
    performed_by: str
    reason: Optional[str] = None
    source: str


@router.get("/admin-actions", response_model=List[AdminAuditLogEntry])
async def get_admin_action_logs(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    action: Optional[str] = None,
    admin_user_id: Optional[str] = None,
    target_user_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    View admin action audit logs.

    Requires admin privileges.

    Args:
        limit: Number of log entries to return
        offset: Pagination offset
        action: Filter by action type
        admin_user_id: Filter by admin user ID
        target_user_id: Filter by target user ID
        db: Database session
        admin: Admin user

    Returns:
        List of admin audit log entries
    """
    try:
        audit_store = AdminAuditStore()
        logs = await audit_store.get_logs(
            db=db,
            limit=limit,
            offset=offset,
            action=action,
            admin_user_id=admin_user_id,
            target_user_id=target_user_id
        )

        return [
            AdminAuditLogEntry(
                id=log.id,
                timestamp=log.timestamp,
                action=log.action,
                admin_username=log.admin_user.username if log.admin_user else "Unknown",
                target_username=log.target_user.username if log.target_user else None,
                target_server_id=log.target_server_id,
                reason=log.reason
            )
            for log in logs
        ]

    except Exception as e:
        logger.error(f"Error retrieving admin action logs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/mcp-access", response_model=List[AdminAuditLogEntry])
async def get_mcp_access_logs(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user_id: Optional[str] = None,
    server_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    View MCP access grant/revoke audit logs.

    Requires admin privileges.

    Args:
        limit: Number of log entries to return
        offset: Pagination offset
        user_id: Filter by user ID
        server_id: Filter by server ID
        db: Database session
        admin: Admin user

    Returns:
        List of MCP access audit log entries
    """
    try:
        audit_store = AdminAuditStore()
        logs = await audit_store.get_mcp_access_logs(
            db=db,
            limit=limit,
            offset=offset,
            user_id=user_id,
            server_id=server_id
        )

        return [
            AdminAuditLogEntry(
                id=log.id,
                timestamp=log.timestamp,
                action=log.action,
                admin_username=log.admin_user.username if log.admin_user else "Unknown",
                target_username=log.target_user.username if log.target_user else None,
                target_server_id=log.target_server_id,
                reason=log.reason
            )
            for log in logs
        ]

    except Exception as e:
        logger.error(f"Error retrieving MCP access logs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/system", response_model=List[SystemAuditLogEntry])
async def get_system_logs(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    action: Optional[str] = None,
    user_id: Optional[str] = None,
    source: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    View system-level audit logs (console app actions).

    Requires admin privileges.

    Args:
        limit: Number of log entries to return
        offset: Pagination offset
        action: Filter by action type
        user_id: Filter by user ID
        source: Filter by source (console/api)
        db: Database session
        admin: Admin user

    Returns:
        List of system audit log entries
    """
    try:
        audit_store = SystemAuditStore()
        logs = await audit_store.get_logs(
            db=db,
            limit=limit,
            offset=offset,
            action=action,
            user_id=user_id,
            source=source
        )

        return [
            SystemAuditLogEntry(
                id=log.id,
                timestamp=log.timestamp,
                action=log.action,
                username=log.username,
                performed_by=log.performed_by,
                reason=log.reason,
                source=log.source
            )
            for log in logs
        ]

    except Exception as e:
        logger.error(f"Error retrieving system logs: {e}")
        raise HTTPException(status_code=500, detail=str(e))
