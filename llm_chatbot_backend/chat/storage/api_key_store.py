"""API key CRUD operations."""
from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.core.models.db_models import APIKey
from llm_chatbot_backend.core.exceptions.exceptions import APIKeyInvalidError
from typing import Optional, List
from datetime import datetime


class APIKeyStore:
    """Manage API keys in database."""

    @staticmethod
    async def create_api_key(
        db: AsyncSession,
        user_id: str,
        key_hash: str,
        name: Optional[str] = None,
        expires_at: Optional[datetime] = None
    ) -> APIKey:
        """Create a new API key."""
        api_key = APIKey(
            user_id=user_id,
            key_hash=key_hash,
            name=name,
            expires_at=expires_at
        )
        db.add(api_key)
        await db.flush()
        await db.refresh(api_key)
        return api_key

    @staticmethod
    async def get_api_key(db: AsyncSession, key_id: str) -> Optional[APIKey]:
        """Get API key by ID."""
        result = await db.execute(
            select(APIKey).where(APIKey.id == key_id)
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def get_api_key_by_hash(db: AsyncSession, key_hash: str) -> Optional[APIKey]:
        """Get API key by hash."""
        result = await db.execute(
            select(APIKey).where(
                APIKey.key_hash == key_hash,
                APIKey.is_active == True
            )
        )
        api_key = result.scalar_one_or_none()

        # Check expiration
        if api_key and api_key.expires_at and api_key.expires_at < datetime.utcnow():
            return None

        return api_key

    @staticmethod
    async def get_user_api_keys(
        db: AsyncSession,
        user_id: str,
        include_inactive: bool = False
    ) -> List[APIKey]:
        """Get all API keys for a user."""
        query = select(APIKey).where(APIKey.user_id == user_id)

        if not include_inactive:
            query = query.where(APIKey.is_active == True)

        result = await db.execute(query.order_by(APIKey.created_at.desc()))
        return list(result.scalars().all())

    @staticmethod
    async def update_last_used(db: AsyncSession, key_id: str) -> None:
        """Update last_used timestamp for an API key."""
        await db.execute(
            update(APIKey)
            .where(APIKey.id == key_id)
            .values(last_used=datetime.utcnow())
        )

    @staticmethod
    async def delete_api_key(db: AsyncSession, key_id: str, user_id: str) -> bool:
        """Delete an API key (only if it belongs to the user)."""
        result = await db.execute(
            delete(APIKey).where(
                APIKey.id == key_id,
                APIKey.user_id == user_id
            )
        )
        return result.rowcount > 0

    @staticmethod
    async def deactivate_api_key(db: AsyncSession, key_id: str, user_id: str) -> None:
        """Deactivate an API key (soft delete)."""
        await db.execute(
            update(APIKey)
            .where(
                APIKey.id == key_id,
                APIKey.user_id == user_id
            )
            .values(is_active=False)
        )

    @staticmethod
    async def count_user_api_keys(db: AsyncSession, user_id: str) -> int:
        """Count active API keys for a user."""
        result = await db.execute(
            select(APIKey).where(
                APIKey.user_id == user_id,
                APIKey.is_active == True
            )
        )
        return len(list(result.scalars().all()))
