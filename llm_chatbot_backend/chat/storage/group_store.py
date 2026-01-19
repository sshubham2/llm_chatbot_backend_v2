"""Group management storage operations."""
import logging
from typing import List, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from llm_chatbot_backend.core.models.db_models import UserGroup, GroupMember, GroupMCPAccess, User

logger = logging.getLogger(__name__)


class GroupStore:
    """Manage user groups in database."""

    @staticmethod
    async def create_group(
        db: AsyncSession,
        name: str,
        created_by: str,
        description: Optional[str] = None
    ) -> UserGroup:
        """
        Create a new user group.

        Args:
            db: Database session
            name: Group name (must be unique)
            created_by: User ID of creator (must be admin)
            description: Optional group description

        Returns:
            Created group

        Raises:
            ValueError: If group name already exists
        """
        # Check if group name already exists
        result = await db.execute(
            select(UserGroup).where(UserGroup.name == name)
        )
        existing = result.scalar_one_or_none()
        if existing:
            raise ValueError(f"Group with name '{name}' already exists")

        # Create group
        group = UserGroup(
            name=name,
            description=description,
            created_by=created_by
        )
        db.add(group)
        await db.flush()
        await db.refresh(group)

        logger.info(f"Created group: {name} (ID: {group.id})")
        return group

    @staticmethod
    async def get_group(db: AsyncSession, group_id: str) -> UserGroup:
        """
        Get group by ID.

        Args:
            db: Database session
            group_id: Group ID

        Returns:
            Group

        Raises:
            ValueError: If group not found
        """
        result = await db.execute(
            select(UserGroup).where(UserGroup.id == group_id)
        )
        group = result.scalar_one_or_none()
        if not group:
            raise ValueError(f"Group not found: {group_id}")
        return group

    @staticmethod
    async def get_group_by_name(db: AsyncSession, name: str) -> Optional[UserGroup]:
        """
        Get group by name.

        Args:
            db: Database session
            name: Group name

        Returns:
            Group or None if not found
        """
        result = await db.execute(
            select(UserGroup).where(UserGroup.name == name)
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def list_groups(
        db: AsyncSession,
        limit: int = 100,
        offset: int = 0
    ) -> List[UserGroup]:
        """
        List all groups.

        Args:
            db: Database session
            limit: Maximum number of groups to return
            offset: Number of groups to skip

        Returns:
            List of groups
        """
        result = await db.execute(
            select(UserGroup)
            .order_by(UserGroup.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    @staticmethod
    async def update_group(
        db: AsyncSession,
        group_id: str,
        name: Optional[str] = None,
        description: Optional[str] = None
    ) -> UserGroup:
        """
        Update group details.

        Args:
            db: Database session
            group_id: Group ID
            name: New name (optional)
            description: New description (optional)

        Returns:
            Updated group
        """
        group = await GroupStore.get_group(db, group_id)

        if name is not None:
            # Check if new name already exists
            existing = await GroupStore.get_group_by_name(db, name)
            if existing and existing.id != group_id:
                raise ValueError(f"Group with name '{name}' already exists")
            group.name = name

        if description is not None:
            group.description = description

        await db.flush()
        await db.refresh(group)
        return group

    @staticmethod
    async def delete_group(db: AsyncSession, group_id: str) -> bool:
        """
        Delete a group.

        Args:
            db: Database session
            group_id: Group ID

        Returns:
            True if deleted
        """
        group = await GroupStore.get_group(db, group_id)
        await db.delete(group)
        await db.flush()
        logger.info(f"Deleted group: {group.name} (ID: {group_id})")
        return True

    # ==================== Group Membership ====================

    @staticmethod
    async def add_member(
        db: AsyncSession,
        group_id: str,
        user_id: str,
        added_by: str,
        role: str = "member"
    ) -> GroupMember:
        """
        Add user to group.

        Args:
            db: Database session
            group_id: Group ID
            user_id: User ID to add
            added_by: Admin user ID who added
            role: Member role (default: "member")

        Returns:
            Group membership record

        Raises:
            ValueError: If already a member
        """
        # Verify group exists
        await GroupStore.get_group(db, group_id)

        # Check if already a member
        result = await db.execute(
            select(GroupMember).where(
                and_(
                    GroupMember.group_id == group_id,
                    GroupMember.user_id == user_id
                )
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            raise ValueError(f"User {user_id} is already a member of group {group_id}")

        # Add member
        member = GroupMember(
            group_id=group_id,
            user_id=user_id,
            added_by=added_by,
            role=role
        )
        db.add(member)
        await db.flush()
        await db.refresh(member)

        logger.info(f"Added user {user_id} to group {group_id}")
        return member

    @staticmethod
    async def remove_member(
        db: AsyncSession,
        group_id: str,
        user_id: str
    ) -> bool:
        """
        Remove user from group.

        Args:
            db: Database session
            group_id: Group ID
            user_id: User ID to remove

        Returns:
            True if removed

        Raises:
            ValueError: If not a member
        """
        result = await db.execute(
            select(GroupMember).where(
                and_(
                    GroupMember.group_id == group_id,
                    GroupMember.user_id == user_id
                )
            )
        )
        member = result.scalar_one_or_none()
        if not member:
            raise ValueError(f"User {user_id} is not a member of group {group_id}")

        await db.delete(member)
        await db.flush()
        logger.info(f"Removed user {user_id} from group {group_id}")
        return True

    @staticmethod
    async def list_group_members(
        db: AsyncSession,
        group_id: str
    ) -> List[GroupMember]:
        """
        List all members of a group.

        Args:
            db: Database session
            group_id: Group ID

        Returns:
            List of group members
        """
        result = await db.execute(
            select(GroupMember)
            .where(GroupMember.group_id == group_id)
            .order_by(GroupMember.added_at.desc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def list_user_groups(
        db: AsyncSession,
        user_id: str
    ) -> List[UserGroup]:
        """
        List all groups a user belongs to.

        Args:
            db: Database session
            user_id: User ID

        Returns:
            List of groups
        """
        result = await db.execute(
            select(UserGroup)
            .join(GroupMember, GroupMember.group_id == UserGroup.id)
            .where(GroupMember.user_id == user_id)
            .order_by(UserGroup.name)
        )
        return list(result.scalars().all())

    @staticmethod
    async def is_member(
        db: AsyncSession,
        group_id: str,
        user_id: str
    ) -> bool:
        """
        Check if user is a member of group.

        Args:
            db: Database session
            group_id: Group ID
            user_id: User ID

        Returns:
            True if member
        """
        result = await db.execute(
            select(func.count(GroupMember.id))
            .where(
                and_(
                    GroupMember.group_id == group_id,
                    GroupMember.user_id == user_id
                )
            )
        )
        count = result.scalar_one()
        return count > 0

    # ==================== Group MCP Access ====================

    @staticmethod
    async def grant_group_access(
        db: AsyncSession,
        group_id: str,
        server_id: str,
        granted_by: str,
        reason: Optional[str] = None,
        expires_at: Optional[datetime] = None
    ) -> GroupMCPAccess:
        """
        Grant MCP server access to a group.

        Args:
            db: Database session
            group_id: Group ID
            server_id: MCP server ID
            granted_by: Admin user ID who granted
            reason: Reason for grant
            expires_at: Optional expiration time

        Returns:
            Group access grant record
        """
        # Verify group exists
        await GroupStore.get_group(db, group_id)

        # Check if access already exists
        result = await db.execute(
            select(GroupMCPAccess).where(
                and_(
                    GroupMCPAccess.group_id == group_id,
                    GroupMCPAccess.server_id == server_id
                )
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            # Update existing grant
            existing.granted_by = granted_by
            existing.granted_at = datetime.utcnow()
            existing.expires_at = expires_at
            existing.reason = reason
            await db.flush()
            await db.refresh(existing)
            logger.info(f"Updated group {group_id} access to server {server_id}")
            return existing

        # Create new grant
        access = GroupMCPAccess(
            group_id=group_id,
            server_id=server_id,
            granted_by=granted_by,
            expires_at=expires_at,
            reason=reason
        )
        db.add(access)
        await db.flush()
        await db.refresh(access)

        logger.info(f"Granted group {group_id} access to server {server_id}")
        return access

    @staticmethod
    async def revoke_group_access(
        db: AsyncSession,
        group_id: str,
        server_id: str
    ) -> bool:
        """
        Revoke MCP server access from a group.

        Args:
            db: Database session
            group_id: Group ID
            server_id: MCP server ID

        Returns:
            True if revoked

        Raises:
            ValueError: If access grant not found
        """
        result = await db.execute(
            select(GroupMCPAccess).where(
                and_(
                    GroupMCPAccess.group_id == group_id,
                    GroupMCPAccess.server_id == server_id
                )
            )
        )
        access = result.scalar_one_or_none()
        if not access:
            raise ValueError(f"Group {group_id} does not have access to server {server_id}")

        await db.delete(access)
        await db.flush()
        logger.info(f"Revoked group {group_id} access to server {server_id}")
        return True

    @staticmethod
    async def list_group_servers(
        db: AsyncSession,
        group_id: str,
        include_expired: bool = False
    ) -> List[GroupMCPAccess]:
        """
        List all MCP servers accessible to a group.

        Args:
            db: Database session
            group_id: Group ID
            include_expired: Include expired grants

        Returns:
            List of group access grants
        """
        query = select(GroupMCPAccess).where(GroupMCPAccess.group_id == group_id)

        if not include_expired:
            query = query.where(
                or_(
                    GroupMCPAccess.expires_at.is_(None),
                    GroupMCPAccess.expires_at > datetime.utcnow()
                )
            )

        result = await db.execute(query.order_by(GroupMCPAccess.granted_at.desc()))
        return list(result.scalars().all())

    @staticmethod
    async def list_server_groups(
        db: AsyncSession,
        server_id: str,
        include_expired: bool = False
    ) -> List[GroupMCPAccess]:
        """
        List all groups with access to an MCP server.

        Args:
            db: Database session
            server_id: MCP server ID
            include_expired: Include expired grants

        Returns:
            List of group access grants
        """
        query = select(GroupMCPAccess).where(GroupMCPAccess.server_id == server_id)

        if not include_expired:
            query = query.where(
                or_(
                    GroupMCPAccess.expires_at.is_(None),
                    GroupMCPAccess.expires_at > datetime.utcnow()
                )
            )

        result = await db.execute(query.order_by(GroupMCPAccess.granted_at.desc()))
        return list(result.scalars().all())

    @staticmethod
    async def get_user_server_access_via_groups(
        db: AsyncSession,
        user_id: str,
        include_expired: bool = False
    ) -> List[str]:
        """
        Get list of server IDs accessible to user via group membership.

        Args:
            db: Database session
            user_id: User ID
            include_expired: Include expired grants

        Returns:
            List of server IDs
        """
        # Get all groups user belongs to
        user_groups = await GroupStore.list_user_groups(db, user_id)
        if not user_groups:
            return []

        group_ids = [g.id for g in user_groups]

        # Get all server access grants for these groups
        query = select(GroupMCPAccess.server_id).where(
            GroupMCPAccess.group_id.in_(group_ids)
        )

        if not include_expired:
            query = query.where(
                or_(
                    GroupMCPAccess.expires_at.is_(None),
                    GroupMCPAccess.expires_at > datetime.utcnow()
                )
            )

        result = await db.execute(query.distinct())
        return list(result.scalars().all())
