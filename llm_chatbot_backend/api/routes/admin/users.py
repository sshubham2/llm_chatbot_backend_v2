"""Admin user management endpoints."""
import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from llm_chatbot_backend.api.dependencies.admin_deps import require_admin
from llm_chatbot_backend.api.dependencies.auth_deps import get_db
from llm_chatbot_backend.core.models.db_models import User, Session, APIKey
from llm_chatbot_backend.chat.storage.user_store import UserStore
from llm_chatbot_backend.chat.storage.admin_audit_store import AdminAuditStore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/users", tags=["admin-users"])


# Helper functions
async def get_user_counts(db: AsyncSession, user_id: str) -> tuple[int, int]:
    """
    Get session and API key counts for a user.

    Args:
        db: Database session
        user_id: User ID

    Returns:
        Tuple of (session_count, api_key_count)
    """
    # Count sessions
    session_result = await db.execute(
        select(func.count(Session.id)).where(Session.user_id == user_id)
    )
    session_count = session_result.scalar_one()

    # Count API keys
    api_key_result = await db.execute(
        select(func.count(APIKey.id)).where(
            APIKey.user_id == user_id,
            APIKey.is_active == True
        )
    )
    api_key_count = api_key_result.scalar_one()

    return session_count, api_key_count


# Response models
class UserInfo(BaseModel):
    """User information for admin."""
    user_id: str
    username: str
    email: str
    is_active: bool
    is_admin: bool
    created_at: str
    session_count: int = 0
    api_key_count: int = 0


@router.get("/", response_model=List[UserInfo])
async def list_users(
    limit: int = 100,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    List all users.

    Requires admin privileges.

    Args:
        limit: Number of users to return
        offset: Pagination offset
        db: Database session
        admin: Admin user

    Returns:
        List of users
    """
    try:
        user_store = UserStore()
        users = await user_store.list_users(db, limit, offset)

        # Build response with counts
        user_infos = []
        for user in users:
            session_count, api_key_count = await get_user_counts(db, user.id)
            user_infos.append(
                UserInfo(
                    user_id=user.id,
                    username=user.username,
                    email=user.email,
                    is_active=user.is_active,
                    is_admin=user.is_admin,
                    created_at=user.created_at.isoformat() if user.created_at else "",
                    session_count=session_count,
                    api_key_count=api_key_count
                )
            )

        return user_infos

    except Exception as e:
        logger.error(f"Error listing users: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/by-username/{username}", response_model=UserInfo)
async def get_user_by_username(
    username: str,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Get detailed user information by username.

    Requires admin privileges.

    Args:
        username: Username
        db: Database session
        admin: Admin user

    Returns:
        User details
    """
    try:
        user_store = UserStore()
        user = await user_store.get_user_by_username(db, username)

        if not user:
            raise HTTPException(status_code=404, detail=f"User not found: {username}")

        # Get counts
        session_count, api_key_count = await get_user_counts(db, user.id)

        return UserInfo(
            user_id=user.id,
            username=user.username,
            email=user.email,
            is_active=user.is_active,
            is_admin=user.is_admin,
            created_at=user.created_at.isoformat() if user.created_at else "",
            session_count=session_count,
            api_key_count=api_key_count
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting user details: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{user_id}", response_model=UserInfo)
async def get_user_details(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Get detailed user information by user ID.

    Requires admin privileges.

    Args:
        user_id: User ID
        db: Database session
        admin: Admin user

    Returns:
        User details
    """
    try:
        user_store = UserStore()
        user = await user_store.get_user(db, user_id)

        # Get counts
        session_count, api_key_count = await get_user_counts(db, user.id)

        return UserInfo(
            user_id=user.id,
            username=user.username,
            email=user.email,
            is_active=user.is_active,
            is_admin=user.is_admin,
            created_at=user.created_at.isoformat() if user.created_at else "",
            session_count=session_count,
            api_key_count=api_key_count
        )

    except Exception as e:
        logger.error(f"Error getting user details: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{user_id}/activate")
async def activate_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Activate a user account.

    Requires admin privileges.

    Args:
        user_id: User ID
        db: Database session
        admin: Admin user

    Returns:
        Activation confirmation
    """
    try:
        user_store = UserStore()
        user = await user_store.update_user(db, user_id, is_active=True)

        # Audit log
        audit_store = AdminAuditStore()
        await audit_store.log_action(
            db=db,
            action="ACTIVATE_USER",
            admin_user_id=admin.id,
            target_user_id=user_id,
            reason="User account activated"
        )

        await db.commit()

        logger.info(f"Admin {admin.username} activated user {user.username}")

        return {
            "status": "activated",
            "user_id": user.id,
            "username": user.username
        }

    except Exception as e:
        await db.rollback()
        logger.error(f"Error activating user: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{user_id}/deactivate")
async def deactivate_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin)
):
    """
    Deactivate a user account (soft delete).

    Requires admin privileges.

    Args:
        user_id: User ID
        db: Database session
        admin: Admin user

    Returns:
        Deactivation confirmation
    """
    try:
        # Prevent admin from deactivating themselves
        if user_id == admin.id:
            raise HTTPException(
                status_code=400,
                detail="Cannot deactivate your own account"
            )

        user_store = UserStore()
        user = await user_store.deactivate_user(db, user_id)

        # Audit log
        audit_store = AdminAuditStore()
        await audit_store.log_action(
            db=db,
            action="DEACTIVATE_USER",
            admin_user_id=admin.id,
            target_user_id=user_id,
            reason="User account deactivated"
        )

        await db.commit()

        logger.info(f"Admin {admin.username} deactivated user {user.username}")

        return {
            "status": "deactivated",
            "user_id": user.id,
            "username": user.username
        }

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error(f"Error deactivating user: {e}")
        raise HTTPException(status_code=500, detail=str(e))
