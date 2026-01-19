"""Admin authentication dependencies."""
from fastapi import Depends, HTTPException
from llm_chatbot_backend.api.dependencies.auth_deps import get_current_user
from llm_chatbot_backend.core.models.db_models import User


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """
    Require the current user to be an admin.

    Args:
        current_user: Authenticated user from get_current_user dependency

    Returns:
        User object if user is admin

    Raises:
        HTTPException: 403 Forbidden if user is not an admin
    """
    if not current_user.is_admin:
        raise HTTPException(
            status_code=403,
            detail="Admin privileges required for this operation"
        )
    return current_user
