"""Authentication logic - password hashing and API key generation."""
from passlib.context import CryptContext
import secrets
import hashlib
from typing import Tuple

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# API key configuration
API_KEY_PREFIX = "llm_"
API_KEY_LENGTH = 32  # 32 hex characters after prefix


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def generate_api_key() -> Tuple[str, str]:
    """
    Generate a new API key.

    Returns:
        Tuple of (api_key, api_key_hash)
        - api_key: The raw key to return to user (only shown once)
        - api_key_hash: The hashed key to store in database
    """
    # Generate random key
    random_part = secrets.token_hex(API_KEY_LENGTH)
    api_key = f"{API_KEY_PREFIX}{random_part}"

    # Hash the key for storage
    api_key_hash = hash_api_key(api_key)

    return api_key, api_key_hash


def hash_api_key(api_key: str) -> str:
    """
    Hash an API key for storage.

    We use SHA-256 for API keys instead of bcrypt because:
    1. API keys are already high-entropy (secure random)
    2. SHA-256 is faster for lookups
    3. We don't need the slow hashing that bcrypt provides for passwords
    """
    return hashlib.sha256(api_key.encode()).hexdigest()


def validate_api_key_format(api_key: str) -> bool:
    """Validate that an API key has the correct format."""
    if not api_key.startswith(API_KEY_PREFIX):
        return False

    # Check length (prefix + 32 hex chars)
    expected_length = len(API_KEY_PREFIX) + API_KEY_LENGTH * 2
    if len(api_key) != expected_length:
        return False

    # Check that the part after prefix is valid hex
    hex_part = api_key[len(API_KEY_PREFIX):]
    try:
        int(hex_part, 16)
        return True
    except ValueError:
        return False
