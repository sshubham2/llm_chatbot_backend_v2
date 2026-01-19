"""MCP server access CRUD operations."""
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.core.models.db_models import MCPServerAccess
from typing import Optional, List
from datetime import datetime


class MCPAccessStore:
    """Manage MCP server access grants in database."""

    @staticmethod
    async def grant_access(
        db: AsyncSession,
        user_id: str,
        server_id: str,
        granted_by: str,
        reason: Optional[str] = None,
        expires_at: Optional[datetime] = None
    ) -> MCPServerAccess:
        """Grant user access to an MCP server."""
        # Check if access already exists
        existing = await MCPAccessStore.get_access(db, user_id, server_id)
        if existing:
            # Update existing grant
            existing.granted_by = granted_by
            existing.granted_at = datetime.utcnow()
            existing.expires_at = expires_at
            existing.reason = reason
            await db.flush()
            await db.refresh(existing)
            return existing

        # Create new grant
        access = MCPServerAccess(
            user_id=user_id,
            server_id=server_id,
            granted_by=granted_by,
            expires_at=expires_at,
            reason=reason
        )
        db.add(access)
        await db.flush()
        await db.refresh(access)
        return access

    @staticmethod
    async def revoke_access(
        db: AsyncSession,
        user_id: str,
        server_id: str
    ) -> bool:
        """Revoke user access to an MCP server."""
        result = await db.execute(
            delete(MCPServerAccess).where(
                MCPServerAccess.user_id == user_id,
                MCPServerAccess.server_id == server_id
            )
        )
        return result.rowcount > 0

    @staticmethod
    async def get_access(
        db: AsyncSession,
        user_id: str,
        server_id: str
    ) -> Optional[MCPServerAccess]:
        """Get a specific access grant."""
        result = await db.execute(
            select(MCPServerAccess).where(
                MCPServerAccess.user_id == user_id,
                MCPServerAccess.server_id == server_id
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def check_access(
        db: AsyncSession,
        user_id: str,
        server_id: str
    ) -> bool:
        """Check if user has access to an MCP server (considering expiration)."""
        access = await MCPAccessStore.get_access(db, user_id, server_id)
        if not access:
            return False

        # Check expiration
        if access.expires_at and access.expires_at < datetime.utcnow():
            return False

        return True

    @staticmethod
    async def list_user_servers(
        db: AsyncSession,
        user_id: str,
        include_expired: bool = False
    ) -> List[MCPServerAccess]:
        """List all MCP servers a user has access to."""
        query = select(MCPServerAccess).where(MCPServerAccess.user_id == user_id)

        if not include_expired:
            # Filter out expired grants
            now = datetime.utcnow()
            query = query.where(
                (MCPServerAccess.expires_at.is_(None)) |
                (MCPServerAccess.expires_at > now)
            )

        result = await db.execute(query.order_by(MCPServerAccess.granted_at.desc()))
        return list(result.scalars().all())

    @staticmethod
    async def list_server_users(
        db: AsyncSession,
        server_id: str,
        include_expired: bool = False
    ) -> List[MCPServerAccess]:
        """List all users who have access to an MCP server."""
        query = select(MCPServerAccess).where(MCPServerAccess.server_id == server_id)

        if not include_expired:
            # Filter out expired grants
            now = datetime.utcnow()
            query = query.where(
                (MCPServerAccess.expires_at.is_(None)) |
                (MCPServerAccess.expires_at > now)
            )

        result = await db.execute(query.order_by(MCPServerAccess.granted_at.desc()))
        return list(result.scalars().all())

    @staticmethod
    async def list_all_grants(
        db: AsyncSession,
        limit: int = 100,
        offset: int = 0,
        include_expired: bool = False
    ) -> List[MCPServerAccess]:
        """List all access grants (paginated)."""
        query = select(MCPServerAccess)

        if not include_expired:
            # Filter out expired grants
            now = datetime.utcnow()
            query = query.where(
                (MCPServerAccess.expires_at.is_(None)) |
                (MCPServerAccess.expires_at > now)
            )

        result = await db.execute(
            query
            .order_by(MCPServerAccess.granted_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    @staticmethod
    async def revoke_all_user_access(
        db: AsyncSession,
        user_id: str
    ) -> int:
        """Revoke all MCP server access for a user."""
        result = await db.execute(
            delete(MCPServerAccess).where(MCPServerAccess.user_id == user_id)
        )
        return result.rowcount

    @staticmethod
    async def revoke_all_server_access(
        db: AsyncSession,
        server_id: str
    ) -> int:
        """Revoke all user access to an MCP server."""
        result = await db.execute(
            delete(MCPServerAccess).where(MCPServerAccess.server_id == server_id)
        )
        return result.rowcount
