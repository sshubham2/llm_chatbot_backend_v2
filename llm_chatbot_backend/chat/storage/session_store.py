"""Session CRUD operations."""
from sqlalchemy import select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.core.models.db_models import Session
from llm_chatbot_backend.core.exceptions.exceptions import SessionNotFoundError
from typing import Optional, List


class SessionStore:
    """Manage chat sessions in database."""

    @staticmethod
    async def create_session(
        db: AsyncSession,
        user_id: str,
        system_prompt_id: Optional[str] = None,
        system_prompt_text: Optional[str] = None
    ) -> Session:
        """Create a new chat session."""
        session = Session(
            user_id=user_id,
            system_prompt_id=system_prompt_id,
            system_prompt_text=system_prompt_text
        )
        db.add(session)
        await db.flush()
        await db.refresh(session)
        return session

    @staticmethod
    async def get_session(db: AsyncSession, session_id: str, user_id: str) -> Session:
        """Get session by ID (only if it belongs to the user)."""
        result = await db.execute(
            select(Session).where(
                Session.id == session_id,
                Session.user_id == user_id
            )
        )
        session = result.scalar_one_or_none()
        if not session:
            raise SessionNotFoundError(f"Session {session_id} not found")
        return session

    @staticmethod
    async def list_sessions(
        db: AsyncSession,
        user_id: str,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Session]:
        """List all sessions for a user."""
        query = select(Session).where(Session.user_id == user_id)

        if status:
            query = query.where(Session.status == status)

        query = query.order_by(Session.updated_at.desc()).limit(limit).offset(offset)
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def update_session_stats(
        db: AsyncSession,
        session_id: str,
        total_tokens: int,
        total_cost: float,
        message_count: int
    ) -> None:
        """Update session statistics with absolute values."""
        await db.execute(
            update(Session)
            .where(Session.id == session_id)
            .values(
                total_tokens=total_tokens,
                total_cost=total_cost,
                message_count=message_count
            )
        )

    @staticmethod
    async def update_session_status(
        db: AsyncSession,
        session_id: str,
        user_id: str,
        status: str
    ) -> Session:
        """Update session status."""
        await db.execute(
            update(Session)
            .where(
                Session.id == session_id,
                Session.user_id == user_id
            )
            .values(status=status)
        )
        return await SessionStore.get_session(db, session_id, user_id)

    @staticmethod
    async def delete_session(db: AsyncSession, session_id: str, user_id: str) -> None:
        """Delete a session and all its messages (only if it belongs to the user)."""
        await db.execute(
            delete(Session).where(
                Session.id == session_id,
                Session.user_id == user_id
            )
        )
