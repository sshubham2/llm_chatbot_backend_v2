"""User CRUD operations."""
from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.core.models.db_models import User
from llm_chatbot_backend.core.exceptions.exceptions import UserNotFoundError
from typing import Optional, List


class UserStore:
    """Manage users in database."""

    @staticmethod
    async def create_user(
        db: AsyncSession,
        username: str,
        email: str,
        password_hash: str
    ) -> User:
        """Create a new user."""
        user = User(
            username=username,
            email=email,
            password_hash=password_hash
        )
        db.add(user)
        await db.flush()
        await db.refresh(user)
        return user

    @staticmethod
    async def get_user(db: AsyncSession, user_id: str) -> User:
        """Get user by ID."""
        result = await db.execute(
            select(User).where(User.id == user_id)
        )
        user = result.scalar_one_or_none()
        if not user:
            raise UserNotFoundError(f"User {user_id} not found")
        return user

    @staticmethod
    async def get_user_by_username(db: AsyncSession, username: str) -> Optional[User]:
        """Get user by username."""
        result = await db.execute(
            select(User).where(User.username == username)
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def get_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
        """Get user by email."""
        result = await db.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def list_users(
        db: AsyncSession,
        limit: int = 100,
        offset: int = 0
    ) -> List[User]:
        """List all users."""
        result = await db.execute(
            select(User)
            .where(User.is_active == True)
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    @staticmethod
    async def update_user(
        db: AsyncSession,
        user_id: str,
        **kwargs
    ) -> User:
        """Update user fields."""
        await db.execute(
            update(User)
            .where(User.id == user_id)
            .values(**kwargs)
        )
        return await UserStore.get_user(db, user_id)

    @staticmethod
    async def delete_user(db: AsyncSession, user_id: str) -> bool:
        """Delete a user (cascade deletes all associated data)."""
        result = await db.execute(
            delete(User).where(User.id == user_id)
        )
        return result.rowcount > 0

    @staticmethod
    async def deactivate_user(db: AsyncSession, user_id: str) -> User:
        """Deactivate a user (soft delete)."""
        return await UserStore.update_user(db, user_id, is_active=False)
