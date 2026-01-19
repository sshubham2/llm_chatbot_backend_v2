"""Admin MCP access management endpoints."""
import logging
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.api.dependencies.admin_deps import require_admin
from llm_chatbot_backend.api.dependencies.auth_deps import get_db
from llm_chatbot_backend.core.models.db_models import User
from llm_chatbot_backend.chat.storage.mcp_access_store import MCPAccessStore
from llm_chatbot_backend.chat.storage.admin_audit_store import AdminAuditStore
from llm_chatbot_backend.chat.storage.user_store import UserStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/mcp", tags=["admin-mcp"])


# Request/Response models
class GrantAccessRequest(BaseModel):
    """Grant MCP server access request."""
    user_id: Optional[str] = None
    username: Optional[str] = None
    server_id: str
    reason: Optional[str] = None
    expires_at: Optional[datetime] = None


class RevokeAccessRequest(BaseModel):
    """Revoke MCP server access request."""
    user_id: Optional[str] = None
    username: Optional[str] = None
    server_id: str
    reason: Optional[str] = None


class MCPAccessInfo(BaseModel):
    """MCP access grant information."""
    id: str
    user_id: str
    username: str
    server_id: str
    granted_at: datetime
    granted_by_id: Optional[str]
    granted_by_username: Optional[str]
    expires_at: Optional[datetime]
    reason: Optional[str]


@router.post("/grant")
async def grant_server_access(
    request: GrantAccessRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Grant user access to an MCP server.

    Requires admin privileges.

    Args:
        request: Grant access details
        db: Database session
        admin: Admin user making the request

    Returns:
        Access grant confirmation
    """
    try:
        # Get user by ID or username
        user_store = UserStore()
        if request.user_id:
            user = await user_store.get_user(db, request.user_id)
        elif request.username:
            user = await user_store.get_user_by_username(db, request.username)
        else:
            raise HTTPException(status_code=400, detail="Either user_id or username must be provided")

        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Grant access
        access_store = MCPAccessStore()
        access = await access_store.grant_access(
            db=db,
            user_id=user.id,
            server_id=request.server_id,
            granted_by=admin.id,
            reason=request.reason,
            expires_at=request.expires_at
        )

        # Audit log
        audit_store = AdminAuditStore()
        await audit_store.log_action(
            db=db,
            action="GRANT_MCP_ACCESS",
            admin_user_id=admin.id,
            target_user_id=user.id,
            target_server_id=request.server_id,
            reason=request.reason
        )

        await db.commit()

        logger.info(f"Admin {admin.username} granted {user.username} access to server {request.server_id}")

        return {
            "status": "granted",
            "user_id": user.id,
            "username": user.username,
            "server_id": request.server_id,
            "access_id": access.id,
            "expires_at": access.expires_at.isoformat() if access.expires_at else None
        }

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error granting MCP access: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to grant access: {str(e)}")


@router.delete("/revoke")
async def revoke_server_access(
    request: RevokeAccessRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Revoke user access to an MCP server.

    Requires admin privileges.

    Args:
        request: Revoke access details
        db: Database session
        admin: Admin user making the request

    Returns:
        Revocation confirmation
    """
    try:
        # Get user by ID or username
        user_store = UserStore()
        if request.user_id:
            user = await user_store.get_user(db, request.user_id)
        elif request.username:
            user = await user_store.get_user_by_username(db, request.username)
        else:
            raise HTTPException(status_code=400, detail="Either user_id or username must be provided")

        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Revoke access
        access_store = MCPAccessStore()
        success = await access_store.revoke_access(
            db=db,
            user_id=user.id,
            server_id=request.server_id
        )

        if not success:
            raise HTTPException(
                status_code=404,
                detail=f"Access grant not found for user {user.username} and server {request.server_id}"
            )

        # Audit log
        audit_store = AdminAuditStore()
        await audit_store.log_action(
            db=db,
            action="REVOKE_MCP_ACCESS",
            admin_user_id=admin.id,
            target_user_id=user.id,
            target_server_id=request.server_id,
            reason=request.reason
        )

        await db.commit()

        logger.info(f"Admin {admin.username} revoked {user.username} access to server {request.server_id}")

        return {
            "status": "revoked",
            "user_id": user.id,
            "username": user.username,
            "server_id": request.server_id
        }

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error revoking MCP access: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to revoke access: {str(e)}")


@router.get("/access/users/{user_id}", response_model=List[MCPAccessInfo])
async def list_user_server_access(
    user_id: str,
    include_expired: bool = False,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    List all MCP servers a user has access to.

    Requires admin privileges.

    Args:
        user_id: User ID
        include_expired: Include expired grants
        db: Database session
        admin: Admin user

    Returns:
        List of server access grants
    """
    try:
        access_store = MCPAccessStore()
        user_store = UserStore()

        # Verify user exists
        user = await user_store.get_user(db, user_id)

        grants = await access_store.list_user_servers(db, user_id, include_expired)

        return [
            MCPAccessInfo(
                id=grant.id,
                user_id=grant.user_id,
                username=user.username,
                server_id=grant.server_id,
                granted_at=grant.granted_at,
                granted_by_id=grant.granted_by,
                granted_by_username=grant.granter.username if grant.granter else None,
                expires_at=grant.expires_at,
                reason=grant.reason
            )
            for grant in grants
        ]

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error listing user server access: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/access/servers/{server_id}", response_model=List[MCPAccessInfo])
async def list_server_user_access(
    server_id: str,
    include_expired: bool = False,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    List all users who have access to an MCP server.

    Requires admin privileges.

    Args:
        server_id: Server ID
        include_expired: Include expired grants
        db: Database session
        admin: Admin user

    Returns:
        List of user access grants
    """
    try:
        access_store = MCPAccessStore()
        grants = await access_store.list_server_users(db, server_id, include_expired)

        return [
            MCPAccessInfo(
                id=grant.id,
                user_id=grant.user_id,
                username=grant.user.username,
                server_id=grant.server_id,
                granted_at=grant.granted_at,
                granted_by_id=grant.granted_by,
                granted_by_username=grant.granter.username if grant.granter else None,
                expires_at=grant.expires_at,
                reason=grant.reason
            )
            for grant in grants
        ]

    except Exception as e:
        logger.error(f"Error listing server user access: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/access/all", response_model=List[MCPAccessInfo])
async def list_all_access_grants(
    limit: int = 100,
    offset: int = 0,
    include_expired: bool = False,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    List all MCP server access grants (paginated).

    Requires admin privileges.

    Args:
        limit: Number of grants to return
        offset: Pagination offset
        include_expired: Include expired grants
        db: Database session
        admin: Admin user

    Returns:
        List of all access grants
    """
    try:
        access_store = MCPAccessStore()
        grants = await access_store.list_all_grants(db, limit, offset, include_expired)

        return [
            MCPAccessInfo(
                id=grant.id,
                user_id=grant.user_id,
                username=grant.user.username,
                server_id=grant.server_id,
                granted_at=grant.granted_at,
                granted_by_id=grant.granted_by,
                granted_by_username=grant.granter.username if grant.granter else None,
                expires_at=grant.expires_at,
                reason=grant.reason
            )
            for grant in grants
        ]

    except Exception as e:
        logger.error(f"Error listing all access grants: {e}")
        raise HTTPException(status_code=500, detail=str(e))
