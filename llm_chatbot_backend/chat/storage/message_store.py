"""Message CRUD operations."""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from llm_chatbot_backend.core.models.db_models import Message, Session
from typing import List, Optional


class MessageStore:
    """Manage chat messages in database."""

    @staticmethod
    async def create_message(
        db: AsyncSession,
        session_id: str,
        role: str,
        content: str,
        tool_calls: Optional[List[str]] = None,
        metadata: Optional[dict] = None,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cost: float = 0.0
    ) -> Message:
        """Create a new message."""
        message = Message(
            session_id=session_id,
            role=role,
            content=content,
            tool_calls=tool_calls,
            metadata=metadata,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=cost
        )
        db.add(message)
        await db.flush()
        await db.refresh(message)
        return message

    @staticmethod
    async def get_messages_by_session(
        db: AsyncSession,
        session_id: str,
        limit: Optional[int] = None
    ) -> List[Message]:
        """Get all messages for a session."""
        query = select(Message).where(
            Message.session_id == session_id
        ).order_by(Message.created_at.asc())

        if limit:
            query = query.limit(limit)

        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_session_with_messages(
        db: AsyncSession,
        session_id: str
    ) -> Session:
        """Get session with all messages loaded."""
        result = await db.execute(
            select(Session)
            .where(Session.id == session_id)
            .options(selectinload(Session.messages))
        )
        return result.scalar_one()

    @staticmethod
    async def get_recent_messages(
        db: AsyncSession,
        session_id: str,
        count: int = 10
    ) -> List[Message]:
        """Get the most recent N messages from a session."""
        result = await db.execute(
            select(Message)
            .where(Message.session_id == session_id)
            .order_by(Message.created_at.desc())
            .limit(count)
        )
        messages = list(result.scalars().all())
        # Return in chronological order
        return list(reversed(messages))
