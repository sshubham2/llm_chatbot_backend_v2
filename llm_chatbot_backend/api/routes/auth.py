"""Authentication and user management routes."""
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.api.dependencies.auth_deps import get_current_user, get_db
from llm_chatbot_backend.api.auth.auth_handler import hash_password, verify_password, generate_api_key
from llm_chatbot_backend.api.middleware.rate_limiter import get_limiter
from llm_chatbot_backend.chat.storage.user_store import UserStore
from llm_chatbot_backend.chat.storage.api_key_store import APIKeyStore
from llm_chatbot_backend.core.models.db_models import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])
limiter = get_limiter()


# Request/Response models
class RegisterRequest(BaseModel):
    """User registration request."""
    username: str = Field(..., min_length=3, max_length=50)
    email: str = Field(..., pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$")
    password: str = Field(..., min_length=8)


class LoginRequest(BaseModel):
    """User login request."""
    username: str
    password: str


class AuthResponse(BaseModel):
    """Authentication response with API key."""
    user_id: str
    api_key: str
    message: str


class APIKeyInfo(BaseModel):
    """API key information."""
    id: str
    name: Optional[str] = None
    last_used: Optional[str] = None
    created_at: str
    expires_at: Optional[str] = None


class CreateAPIKeyRequest(BaseModel):
    """Create API key request."""
    name: str = Field(None, max_length=100)


class DeleteAccountRequest(BaseModel):
    """Delete account confirmation."""
    password: str


@router.post("/register", response_model=AuthResponse)
@limiter.limit("5/minute")  # Prevent mass account creation
async def register(
    http_request: Request,
    request: RegisterRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Register a new user and generate API key.

    Args:
        request: Registration details
        db: Database session

    Returns:
        User ID and API key
    """
    try:
        user_store = UserStore()
        api_key_store = APIKeyStore()

        # Check if user already exists
        existing_user = await user_store.get_user_by_username(db, request.username)
        if existing_user:
            raise HTTPException(status_code=400, detail="Username already exists")

        existing_email = await user_store.get_user_by_email(db, request.email)
        if existing_email:
            raise HTTPException(status_code=400, detail="Email already registered")

        # Hash password
        password_hash = hash_password(request.password)

        # Create user
        user = await user_store.create_user(
            db=db,
            username=request.username,
            email=request.email,
            password_hash=password_hash
        )

        # Generate API key
        api_key, api_key_hash = generate_api_key()

        # Store API key
        await api_key_store.create_api_key(
            db=db,
            user_id=user.id,
            key_hash=api_key_hash,
            name="Default API Key"
        )

        logger.info(f"User registered: {user.username} ({user.id})")

        return AuthResponse(
            user_id=user.id,
            api_key=api_key,
            message="User registered successfully"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Registration error: {e}")
        raise HTTPException(status_code=500, detail="Registration failed")


@router.post("/login", response_model=AuthResponse)
@limiter.limit("10/minute")  # Prevent brute force attacks
async def login(
    http_request: Request,
    request: LoginRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    User login. Returns existing API key or generates new one if none exist.

    Args:
        request: Login credentials
        db: Database session

    Returns:
        User ID and API key
    """
    try:
        user_store = UserStore()
        api_key_store = APIKeyStore()

        # Get user
        user = await user_store.get_user_by_username(db, request.username)
        if not user:
            raise HTTPException(status_code=401, detail="Invalid credentials")

        # Verify password
        if not verify_password(request.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        # Check if user has any active API keys
        api_keys = await api_key_store.get_user_api_keys(db, user.id)

        if api_keys:
            # Return the first active API key
            # Note: We can't return the actual key (it's hashed),
            # so we return a message telling them to use their existing key
            return AuthResponse(
                user_id=user.id,
                api_key="<use_your_existing_key>",
                message=f"Login successful. You have {len(api_keys)} existing API key(s). Use /auth/api-keys to manage them."
            )
        else:
            # Generate new API key if user has none
            api_key, api_key_hash = generate_api_key()

            await api_key_store.create_api_key(
                db=db,
                user_id=user.id,
                key_hash=api_key_hash,
                name="Login API Key"
            )

            logger.info(f"User logged in (new key generated): {user.username}")

            return AuthResponse(
                user_id=user.id,
                api_key=api_key,
                message="Login successful. New API key generated."
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(status_code=500, detail="Login failed")


@router.get("/api-keys", response_model=List[APIKeyInfo])
async def list_api_keys(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List user's API keys (metadata only, not the actual keys).

    Args:
        db: Database session
        current_user: Authenticated user

    Returns:
        List of API key information
    """
    try:
        api_key_store = APIKeyStore()
        api_keys = await api_key_store.get_user_api_keys(db, current_user.id)

        return [
            APIKeyInfo(
                id=key.id,
                name=key.name,
                last_used=key.last_used.isoformat() if key.last_used else None,
                created_at=key.created_at.isoformat() if key.created_at else "",
                expires_at=key.expires_at.isoformat() if key.expires_at else None
            )
            for key in api_keys
        ]

    except Exception as e:
        logger.error(f"Error listing API keys: {e}")
        raise HTTPException(status_code=500, detail="Failed to list API keys")


@router.post("/api-keys", response_model=AuthResponse)
async def create_api_key(
    request: CreateAPIKeyRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new API key for the user.

    Args:
        request: API key creation details
        db: Database session
        current_user: Authenticated user

    Returns:
        New API key (only time it's shown in plain text)
    """
    try:
        api_key_store = APIKeyStore()

        # Generate new API key
        api_key, api_key_hash = generate_api_key()

        # Store API key
        await api_key_store.create_api_key(
            db=db,
            user_id=current_user.id,
            key_hash=api_key_hash,
            name=request.name or "API Key"
        )

        logger.info(f"New API key created for user {current_user.username}")

        return AuthResponse(
            user_id=current_user.id,
            api_key=api_key,
            message="API key created successfully. Save it now - you won't be able to see it again."
        )

    except Exception as e:
        logger.error(f"Error creating API key: {e}")
        raise HTTPException(status_code=500, detail="Failed to create API key")


@router.delete("/api-keys/{key_name}")
async def delete_api_key(
    key_name: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete an API key by name.

    Args:
        key_name: API key name to delete
        db: Database session
        current_user: Authenticated user

    Returns:
        Deletion confirmation
    """
    try:
        api_key_store = APIKeyStore()

        # Get all user's API keys and find by name
        user_keys = await api_key_store.get_user_api_keys(db, current_user.id)
        key = None
        for k in user_keys:
            if k.name == key_name:
                key = k
                break

        if not key:
            raise HTTPException(status_code=404, detail=f"API key '{key_name}' not found")

        # Delete the key
        success = await api_key_store.delete_api_key(db, key.id, current_user.id)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to delete API key")

        logger.info(f"API key deleted: {key_name} (ID: {key.id}) by user {current_user.username}")

        return {
            "status": "deleted",
            "name": key_name,
            "id": key.id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting API key: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete API key")


@router.delete("/account")
async def delete_account(
    request: DeleteAccountRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete user account and all associated data.

    This will cascade delete:
    - All API keys
    - All sessions
    - All messages
    - All custom prompts

    Args:
        request: Password confirmation
        db: Database session
        current_user: Authenticated user

    Returns:
        Deletion confirmation
    """
    try:
        user_store = UserStore()

        # Verify password
        if not verify_password(request.password, current_user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid password")

        # Delete user (cascade deletes all related data)
        success = await user_store.delete_user(db, current_user.id)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to delete account")

        logger.info(f"Account deleted: {current_user.username} ({current_user.id})")

        return {
            "status": "deleted",
            "message": "Account and all data deleted successfully"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting account: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete account")


@router.get("/me")
async def get_current_user_info(
    current_user: User = Depends(get_current_user)
):
    """
    Get current user information.

    Args:
        current_user: Authenticated user

    Returns:
        User information
    """
    return {
        "user_id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "is_active": current_user.is_active,
        "created_at": current_user.created_at.isoformat() if current_user.created_at else None
    }
