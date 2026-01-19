"""Admin group management endpoints."""
import logging
from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.api.dependencies.admin_deps import require_admin
from llm_chatbot_backend.api.dependencies.auth_deps import get_db
from llm_chatbot_backend.core.models.db_models import User
from llm_chatbot_backend.chat.storage.group_store import GroupStore
from llm_chatbot_backend.chat.storage.user_store import UserStore
from llm_chatbot_backend.chat.storage.admin_audit_store import AdminAuditStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/groups", tags=["admin-groups"])


# Request models
class CreateGroupRequest(BaseModel):
    """Request to create a group."""
    name: str
    description: Optional[str] = None


class UpdateGroupRequest(BaseModel):
    """Request to update a group."""
    name: Optional[str] = None
    description: Optional[str] = None


class AddMemberRequest(BaseModel):
    """Request to add member to group."""
    user_id: Optional[str] = None
    username: Optional[str] = None
    role: str = "member"


class GrantGroupAccessRequest(BaseModel):
    """Request to grant MCP access to a group."""
    server_id: str
    reason: Optional[str] = None
    expires_at: Optional[datetime] = None


# Response models
class GroupInfo(BaseModel):
    """Group information."""
    group_id: str
    name: str
    description: Optional[str]
    member_count: int
    server_count: int
    created_at: str
    created_by: str


class GroupMemberInfo(BaseModel):
    """Group member information."""
    user_id: str
    username: str
    email: str
    role: str
    added_at: str


class GroupServerInfo(BaseModel):
    """Group server access information."""
    server_id: str
    granted_at: str
    granted_by: str
    expires_at: Optional[str]
    reason: Optional[str]


# ==================== Group CRUD ====================

@router.post("/", response_model=GroupInfo)
async def create_group(
    request: CreateGroupRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Create a new user group.

    Requires admin privileges.

    Args:
        request: Group creation request
        db: Database session
        admin: Admin user

    Returns:
        Created group information
    """
    try:
        group_store = GroupStore()
        group = await group_store.create_group(
            db=db,
            name=request.name,
            description=request.description,
            created_by=admin.id
        )

        # Audit log
        audit_store = AdminAuditStore()
        await audit_store.log_action(
            db=db,
            action="CREATE_GROUP",
            admin_user_id=admin.id,
            reason=f"Created group: {request.name}"
        )

        await db.commit()

        # Get member and server counts (both 0 for new group)
        return GroupInfo(
            group_id=group.id,
            name=group.name,
            description=group.description,
            member_count=0,
            server_count=0,
            created_at=group.created_at.isoformat() if group.created_at else "",
            created_by=admin.username
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await db.rollback()
        logger.error(f"Error creating group: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/", response_model=List[GroupInfo])
async def list_groups(
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    List all groups.

    Requires admin privileges.

    Args:
        limit: Maximum number of groups to return
        offset: Pagination offset
        db: Database session
        admin: Admin user

    Returns:
        List of groups
    """
    try:
        group_store = GroupStore()
        groups = await group_store.list_groups(db, limit, offset)

        # Build response with counts
        group_infos = []
        for group in groups:
            members = await group_store.list_group_members(db, group.id)
            servers = await group_store.list_group_servers(db, group.id, include_expired=False)

            group_infos.append(
                GroupInfo(
                    group_id=group.id,
                    name=group.name,
                    description=group.description,
                    member_count=len(members),
                    server_count=len(servers),
                    created_at=group.created_at.isoformat() if group.created_at else "",
                    created_by=group.creator.username if group.creator else ""
                )
            )

        return group_infos

    except Exception as e:
        logger.error(f"Error listing groups: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{group_id}", response_model=GroupInfo)
async def get_group(
    group_id: str,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Get group details.

    Requires admin privileges.

    Args:
        group_id: Group ID
        db: Database session
        admin: Admin user

    Returns:
        Group information
    """
    try:
        group_store = GroupStore()
        group = await group_store.get_group(db, group_id)

        members = await group_store.list_group_members(db, group.id)
        servers = await group_store.list_group_servers(db, group.id, include_expired=False)

        return GroupInfo(
            group_id=group.id,
            name=group.name,
            description=group.description,
            member_count=len(members),
            server_count=len(servers),
            created_at=group.created_at.isoformat() if group.created_at else "",
            created_by=group.creator.username if group.creator else ""
        )

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting group: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{group_id}", response_model=GroupInfo)
async def update_group(
    group_id: str,
    request: UpdateGroupRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Update group details.

    Requires admin privileges.

    Args:
        group_id: Group ID
        request: Update request
        db: Database session
        admin: Admin user

    Returns:
        Updated group information
    """
    try:
        group_store = GroupStore()
        group = await group_store.update_group(
            db=db,
            group_id=group_id,
            name=request.name,
            description=request.description
        )

        # Audit log
        audit_store = AdminAuditStore()
        await audit_store.log_action(
            db=db,
            action="UPDATE_GROUP",
            admin_user_id=admin.id,
            reason=f"Updated group: {group.name}"
        )

        await db.commit()

        members = await group_store.list_group_members(db, group.id)
        servers = await group_store.list_group_servers(db, group.id, include_expired=False)

        return GroupInfo(
            group_id=group.id,
            name=group.name,
            description=group.description,
            member_count=len(members),
            server_count=len(servers),
            created_at=group.created_at.isoformat() if group.created_at else "",
            created_by=group.creator.username if group.creator else ""
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await db.rollback()
        logger.error(f"Error updating group: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{group_id}")
async def delete_group(
    group_id: str,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Delete a group.

    Requires admin privileges.

    Args:
        group_id: Group ID
        db: Database session
        admin: Admin user

    Returns:
        Deletion confirmation
    """
    try:
        group_store = GroupStore()
        group = await group_store.get_group(db, group_id)
        group_name = group.name

        await group_store.delete_group(db, group_id)

        # Audit log
        audit_store = AdminAuditStore()
        await audit_store.log_action(
            db=db,
            action="DELETE_GROUP",
            admin_user_id=admin.id,
            reason=f"Deleted group: {group_name}"
        )

        await db.commit()

        return {
            "status": "deleted",
            "group_id": group_id,
            "name": group_name
        }

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        await db.rollback()
        logger.error(f"Error deleting group: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== Group Membership ====================

@router.post("/{group_id}/members", response_model=GroupMemberInfo)
async def add_member(
    group_id: str,
    request: AddMemberRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Add user to group.

    Requires admin privileges.

    Args:
        group_id: Group ID
        request: Add member request
        db: Database session
        admin: Admin user

    Returns:
        Member information
    """
    try:
        # Get user by ID or username
        user_store = UserStore()
        if request.user_id:
            user = await user_store.get_user(db, request.user_id)
        elif request.username:
            user = await user_store.get_user_by_username(db, request.username)
            if not user:
                raise HTTPException(status_code=404, detail=f"User not found: {request.username}")
        else:
            raise HTTPException(status_code=400, detail="Either user_id or username must be provided")

        # Add to group
        group_store = GroupStore()
        member = await group_store.add_member(
            db=db,
            group_id=group_id,
            user_id=user.id,
            added_by=admin.id,
            role=request.role
        )

        # Audit log
        audit_store = AdminAuditStore()
        await audit_store.log_action(
            db=db,
            action="ADD_GROUP_MEMBER",
            admin_user_id=admin.id,
            target_user_id=user.id,
            reason=f"Added user {user.username} to group {group_id}"
        )

        await db.commit()

        return GroupMemberInfo(
            user_id=user.id,
            username=user.username,
            email=user.email,
            role=member.role,
            added_at=member.added_at.isoformat() if member.added_at else ""
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await db.rollback()
        logger.error(f"Error adding member to group: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{group_id}/members/{user_id}")
async def remove_member(
    group_id: str,
    user_id: str,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Remove user from group.

    Requires admin privileges.

    Args:
        group_id: Group ID
        user_id: User ID
        db: Database session
        admin: Admin user

    Returns:
        Removal confirmation
    """
    try:
        user_store = UserStore()
        user = await user_store.get_user(db, user_id)

        group_store = GroupStore()
        await group_store.remove_member(db, group_id, user_id)

        # Audit log
        audit_store = AdminAuditStore()
        await audit_store.log_action(
            db=db,
            action="REMOVE_GROUP_MEMBER",
            admin_user_id=admin.id,
            target_user_id=user_id,
            reason=f"Removed user {user.username} from group {group_id}"
        )

        await db.commit()

        return {
            "status": "removed",
            "group_id": group_id,
            "user_id": user_id
        }

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        await db.rollback()
        logger.error(f"Error removing member from group: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{group_id}/members", response_model=List[GroupMemberInfo])
async def list_members(
    group_id: str,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    List all members of a group.

    Requires admin privileges.

    Args:
        group_id: Group ID
        db: Database session
        admin: Admin user

    Returns:
        List of group members
    """
    try:
        group_store = GroupStore()
        members = await group_store.list_group_members(db, group_id)

        member_infos = [
            GroupMemberInfo(
                user_id=m.user.id,
                username=m.user.username,
                email=m.user.email,
                role=m.role,
                added_at=m.added_at.isoformat() if m.added_at else ""
            )
            for m in members
        ]

        return member_infos

    except Exception as e:
        logger.error(f"Error listing group members: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== Group MCP Access ====================

@router.post("/{group_id}/servers", response_model=GroupServerInfo)
async def grant_server_access(
    group_id: str,
    request: GrantGroupAccessRequest,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Grant MCP server access to a group.

    Requires admin privileges.

    Args:
        group_id: Group ID
        request: Grant request
        db: Database session
        admin: Admin user

    Returns:
        Access grant information
    """
    try:
        group_store = GroupStore()
        access = await group_store.grant_group_access(
            db=db,
            group_id=group_id,
            server_id=request.server_id,
            granted_by=admin.id,
            reason=request.reason,
            expires_at=request.expires_at
        )

        # Audit log
        audit_store = AdminAuditStore()
        await audit_store.log_action(
            db=db,
            action="GRANT_GROUP_MCP_ACCESS",
            admin_user_id=admin.id,
            target_server_id=request.server_id,
            reason=f"Granted group {group_id} access to server {request.server_id}"
        )

        await db.commit()

        return GroupServerInfo(
            server_id=access.server_id,
            granted_at=access.granted_at.isoformat() if access.granted_at else "",
            granted_by=admin.username,
            expires_at=access.expires_at.isoformat() if access.expires_at else None,
            reason=access.reason
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        await db.rollback()
        logger.error(f"Error granting group server access: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{group_id}/servers/{server_id}")
async def revoke_server_access(
    group_id: str,
    server_id: str,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Revoke MCP server access from a group.

    Requires admin privileges.

    Args:
        group_id: Group ID
        server_id: MCP server ID
        db: Database session
        admin: Admin user

    Returns:
        Revocation confirmation
    """
    try:
        group_store = GroupStore()
        await group_store.revoke_group_access(db, group_id, server_id)

        # Audit log
        audit_store = AdminAuditStore()
        await audit_store.log_action(
            db=db,
            action="REVOKE_GROUP_MCP_ACCESS",
            admin_user_id=admin.id,
            target_server_id=server_id,
            reason=f"Revoked group {group_id} access to server {server_id}"
        )

        await db.commit()

        return {
            "status": "revoked",
            "group_id": group_id,
            "server_id": server_id
        }

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        await db.rollback()
        logger.error(f"Error revoking group server access: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{group_id}/servers", response_model=List[GroupServerInfo])
async def list_group_servers(
    group_id: str,
    include_expired: bool = False,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    List all MCP servers accessible to a group.

    Requires admin privileges.

    Args:
        group_id: Group ID
        include_expired: Include expired grants
        db: Database session
        admin: Admin user

    Returns:
        List of server access grants
    """
    try:
        group_store = GroupStore()
        servers = await group_store.list_group_servers(db, group_id, include_expired)

        server_infos = [
            GroupServerInfo(
                server_id=s.server_id,
                granted_at=s.granted_at.isoformat() if s.granted_at else "",
                granted_by=s.granter.username if s.granter else "",
                expires_at=s.expires_at.isoformat() if s.expires_at else None,
                reason=s.reason
            )
            for s in servers
        ]

        return server_infos

    except Exception as e:
        logger.error(f"Error listing group servers: {e}")
        raise HTTPException(status_code=500, detail=str(e))
