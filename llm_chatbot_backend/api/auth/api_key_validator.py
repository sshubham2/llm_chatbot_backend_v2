"""API key validation."""
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.chat.storage.api_key_store import APIKeyStore
from llm_chatbot_backend.chat.storage.user_store import UserStore
from llm_chatbot_backend.api.auth.auth_handler import hash_api_key, validate_api_key_format
from llm_chatbot_backend.core.models.db_models import User
from llm_chatbot_backend.core.exceptions.exceptions import APIKeyInvalidError, UserNotFoundError
from typing import Optional
import logging

logger = logging.getLogger(__name__)


async def validate_api_key(db: AsyncSession, api_key: str) -> User:
    """
    Validate an API key and return the associated user.

    Args:
        db: Database session
        api_key: The raw API key from the request

    Returns:
        User object if valid

    Raises:
        APIKeyInvalidError: If the key is invalid or expired
        UserNotFoundError: If the user doesn't exist or is inactive
    """
    # First check format
    if not validate_api_key_format(api_key):
        logger.warning("Invalid API key format")
        raise APIKeyInvalidError("Invalid API key format")

    # Hash the key to look it up
    key_hash = hash_api_key(api_key)

    # Look up the key in database
    api_key_obj = await APIKeyStore.get_api_key_by_hash(db, key_hash)

    if not api_key_obj:
        logger.warning("API key not found or expired")
        raise APIKeyInvalidError("Invalid or expired API key")

    # Get the user
    user = await UserStore.get_user(db, api_key_obj.user_id)

    if not user.is_active:
        logger.warning(f"User {user.id} is not active")
        raise UserNotFoundError("User account is not active")

    # Update last_used timestamp (don't await, fire and forget)
    # We do this in the background to avoid slowing down the request
    try:
        await APIKeyStore.update_last_used(db, api_key_obj.id)
    except Exception as e:
        logger.error(f"Failed to update API key last_used: {e}")

    return user
