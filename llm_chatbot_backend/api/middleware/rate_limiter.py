"""Rate limiting middleware and configuration."""
import logging
from pathlib import Path
from typing import Optional, Callable
from fastapi import Request, Response
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from config.settings import get_settings

logger = logging.getLogger(__name__)


def get_user_identifier(request: Request) -> str:
    """
    Get unique identifier for rate limiting.

    Priority:
    1. User ID from authenticated user (most specific)
    2. API key from header
    3. IP address (fallback)

    Args:
        request: FastAPI request

    Returns:
        Unique identifier string
    """
    # Try to get authenticated user
    user = getattr(request.state, "user", None)
    if user:
        return f"user:{user.id}"

    # Try to get API key from Authorization header
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        api_key = auth_header[7:]
        # Use first 16 chars of API key for rate limiting
        return f"apikey:{api_key[:16]}"

    # Fallback to IP address
    return f"ip:{get_remote_address(request)}"


def get_storage_uri():
    """
    Get storage backend URI for rate limiting.

    Returns:
        Storage URI string or None for in-memory storage
    """
    settings = get_settings()
    rate_limit_config = settings.rate_limits
    backend = rate_limit_config.get("storage", {}).get("backend", "disk")

    if backend == "disk":
        # Use diskcache for persistent, isolated storage
        disk_config = rate_limit_config["storage"].get("disk", {})
        cache_dir = disk_config.get("directory", "./data/rate_limit_cache")

        # Ensure directory exists
        cache_path = Path(cache_dir)
        cache_path.mkdir(parents=True, exist_ok=True)

        # Return diskcache URI format
        return f"diskcache://{cache_path.absolute()}"

    # Use in-memory storage (non-persistent)
    return None


def create_limiter() -> Limiter:
    """
    Create and configure rate limiter.

    Returns:
        Configured Limiter instance
    """
    settings = get_settings()
    rate_limit_config = settings.rate_limits

    # Get storage backend
    storage_uri = get_storage_uri()

    # Create limiter
    limiter = Limiter(
        key_func=get_user_identifier,
        storage_uri=storage_uri,
        default_limits=[
            f"{rate_limit_config['per_user']['default']['requests_per_minute']}/minute",
            f"{rate_limit_config['per_user']['default']['requests_per_hour']}/hour",
            f"{rate_limit_config['per_user']['default']['requests_per_day']}/day"
        ],
        headers_enabled=rate_limit_config.get("response", {}).get("include_headers", True),
        strategy="fixed-window",  # Options: fixed-window, moving-window
        swallow_errors=False,  # Raise errors in development
    )

    backend = rate_limit_config.get("storage", {}).get("backend", "disk")
    logger.info(f"Rate limiter initialized with storage: {backend} ({storage_uri or 'in-memory'})")

    return limiter


def get_user_limits(request: Request) -> list[str]:
    """
    Get rate limits for current user based on their role.

    Args:
        request: FastAPI request

    Returns:
        List of rate limit strings (e.g., ["60/minute", "1000/hour"])
    """
    settings = get_settings()
    rate_limit_config = settings.rate_limits

    # Check if user is admin
    user = getattr(request.state, "user", None)
    if user and user.is_admin:
        admin_limits = rate_limit_config["per_user"]["admin"]
        return [
            f"{admin_limits['requests_per_minute']}/minute",
            f"{admin_limits['requests_per_hour']}/hour",
            f"{admin_limits['requests_per_day']}/day"
        ]

    # Default user limits
    default_limits = rate_limit_config["per_user"]["default"]
    return [
        f"{default_limits['requests_per_minute']}/minute",
        f"{default_limits['requests_per_hour']}/hour",
        f"{default_limits['requests_per_day']}/day"
    ]


# Global limiter instance
limiter = create_limiter()


def get_limiter() -> Limiter:
    """Get the global limiter instance."""
    return limiter
