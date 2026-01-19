"""FastAPI authentication dependencies."""
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.chat.storage.database import get_database
from llm_chatbot_backend.api.auth.api_key_validator import validate_api_key
from llm_chatbot_backend.core.models.db_models import User
from llm_chatbot_backend.core.exceptions.exceptions import APIKeyInvalidError, UserNotFoundError
from typing import AsyncGenerator

# Security scheme for Swagger UI
security = HTTPBearer()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Get database session dependency."""
    db = get_database()
    async with db.get_session() as session:
        yield session


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db)
) -> User:
    """
    Get the current authenticated user from API key.

    This dependency should be used on all protected endpoints.

    Usage:
        @router.get("/protected")
        async def protected_route(user: User = Depends(get_current_user)):
            # user is authenticated
            pass
    """
    try:
        # Extract the API key from the Authorization header
        api_key = credentials.credentials

        # Validate and get user
        user = await validate_api_key(db, api_key)

        return user

    except (APIKeyInvalidError, UserNotFoundError) as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication failed"
        )


async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    Get current user and verify they are active.

    This is an additional layer if you need to double-check active status.
    """
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is not active"
        )
    return current_user
