"""Admin role management operations."""
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from llm_chatbot_backend.core.models.db_models import User
from llm_chatbot_backend.admin.audit_logger import AuditLogger
from typing import Optional, List

logger = logging.getLogger(__name__)


class AdminManager:
    """Manage admin role assignments."""

    def __init__(self):
        self.audit_logger = AuditLogger()

    async def grant_admin(
        self,
        db: AsyncSession,
        username: str,
        reason: str,
        performed_by: str = "system"
    ) -> tuple[bool, str]:
        """
        Grant admin privileges to a user.

        Args:
            db: Database session
            username: Username or email
            reason: Reason for granting admin
            performed_by: Who is performing this action

        Returns:
            (success: bool, message: str)
        """
        try:
            # Find user by username or email
            user = await self._find_user(db, username)
            if not user:
                return False, f"User not found: {username}"

            # Check if already admin
            if user.is_admin:
                return False, f"User {username} is already an admin"

            # Grant admin role
            user.is_admin = True
            await db.commit()

            # Audit log
            await self.audit_logger.log(
                db=db,
                action="GRANT_ADMIN",
                user_id=user.id,
                username=user.username,
                performed_by=performed_by,
                reason=reason
            )

            logger.info(f"Admin role granted to {username} by {performed_by}")
            return True, f"Admin role granted to {username}"

        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to grant admin role: {e}")
            return False, f"Error: {str(e)}"

    async def revoke_admin(
        self,
        db: AsyncSession,
        username: str,
        reason: str,
        performed_by: str = "system"
    ) -> tuple[bool, str]:
        """
        Revoke admin privileges from a user.

        Args:
            db: Database session
            username: Username or email
            reason: Reason for revoking admin
            performed_by: Who is performing this action

        Returns:
            (success: bool, message: str)
        """
        try:
            # Find user by username or email
            user = await self._find_user(db, username)
            if not user:
                return False, f"User not found: {username}"

            # Check if user is admin
            if not user.is_admin:
                return False, f"User {username} is not an admin"

            # Revoke admin role
            user.is_admin = False
            await db.commit()

            # Audit log
            await self.audit_logger.log(
                db=db,
                action="REVOKE_ADMIN",
                user_id=user.id,
                username=user.username,
                performed_by=performed_by,
                reason=reason
            )

            logger.info(f"Admin role revoked from {username} by {performed_by}")
            return True, f"Admin role revoked from {username}"

        except Exception as e:
            await db.rollback()
            logger.error(f"Failed to revoke admin role: {e}")
            return False, f"Error: {str(e)}"

    async def list_admins(self, db: AsyncSession) -> List[User]:
        """List all admin users."""
        try:
            result = await db.execute(
                select(User).where(User.is_admin == True, User.is_active == True)
            )
            return list(result.scalars().all())
        except Exception as e:
            logger.error(f"Failed to list admins: {e}")
            return []

    async def _find_user(self, db: AsyncSession, identifier: str) -> Optional[User]:
        """Find user by username or email."""
        # Try username first
        result = await db.execute(
            select(User).where(User.username == identifier)
        )
        user = result.scalar_one_or_none()

        # Try email if not found
        if not user:
            result = await db.execute(
                select(User).where(User.email == identifier)
            )
            user = result.scalar_one_or_none()

        return user
