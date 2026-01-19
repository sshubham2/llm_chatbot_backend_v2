"""Session management endpoints."""
import logging
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.api.dependencies.auth_deps import get_current_user, get_db
from llm_chatbot_backend.core.models.db_models import User
from llm_chatbot_backend.chat.storage.session_store import SessionStore
from llm_chatbot_backend.chat.chat_service import get_chat_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/sessions", tags=["sessions"])


# Response models
class SessionInfo(BaseModel):
    """Session information."""
    id: str
    status: str
    total_tokens: int
    total_cost: float
    message_count: int
    created_at: str
    updated_at: str


class SessionListResponse(BaseModel):
    """List of sessions."""
    sessions: List[SessionInfo]
    total: int


@router.get("/", response_model=SessionListResponse)
async def list_sessions(
    limit: int = 50,
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List user's chat sessions.

    Requires API key authentication.

    Args:
        limit: Maximum number of sessions to return
        offset: Number of sessions to skip
        db: Database session
        current_user: Authenticated user

    Returns:
        List of user's sessions
    """
    try:
        session_store = SessionStore()
        sessions = await session_store.list_sessions(
            db=db,
            user_id=current_user.id,
            limit=limit,
            offset=offset
        )

        session_list = [
            SessionInfo(
                id=s.id,
                status=s.status,
                total_tokens=s.total_tokens,
                total_cost=s.total_cost,
                message_count=s.message_count,
                created_at=s.created_at.isoformat() if s.created_at else "",
                updated_at=s.updated_at.isoformat() if s.updated_at else ""
            )
            for s in sessions
        ]

        return SessionListResponse(
            sessions=session_list,
            total=len(session_list)
        )

    except Exception as e:
        logger.error(f"Error listing sessions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{session_id}")
async def get_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get session with full message history.

    Requires API key authentication.

    Args:
        session_id: Session ID
        db: Database session
        current_user: Authenticated user

    Returns:
        Session with messages
    """
    try:
        chat_service = get_chat_service()
        result = await chat_service.get_session_history(
            db=db,
            user=current_user,
            session_id=session_id
        )

        return result

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting session {session_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete a session and all its messages.

    Requires API key authentication.

    Args:
        session_id: Session ID
        db: Database session
        current_user: Authenticated user

    Returns:
        Deletion confirmation
    """
    try:
        session_store = SessionStore()
        success = await session_store.delete_session(
            db=db,
            session_id=session_id,
            user_id=current_user.id
        )

        if not success:
            raise HTTPException(
                status_code=404,
                detail="Session not found or unauthorized"
            )

        return {
            "status": "deleted",
            "session_id": session_id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting session {session_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))
