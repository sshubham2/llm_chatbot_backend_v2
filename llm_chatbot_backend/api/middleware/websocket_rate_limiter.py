"""WebSocket rate limiting using diskcache."""
import logging
import time
from pathlib import Path
from typing import Optional
from diskcache import Cache
from config.settings import get_settings

logger = logging.getLogger(__name__)


class WebSocketRateLimiter:
    """
    Rate limiter for WebSocket connections.

    Uses diskcache for persistent, isolated storage.
    Tracks both connection attempts and messages per connection.
    """

    def __init__(self):
        """Initialize WebSocket rate limiter with diskcache."""
        settings = get_settings()
        rate_limit_config = settings.rate_limits

        # Get cache directory
        storage_config = rate_limit_config.get("storage", {})
        disk_config = storage_config.get("disk", {})
        cache_dir = disk_config.get("directory", "./data/rate_limit_cache")

        # Ensure directory exists
        cache_path = Path(cache_dir)
        cache_path.mkdir(parents=True, exist_ok=True)

        # Create cache instance
        self.cache = Cache(str(cache_path / "websocket"))

        # Get WebSocket limits from config
        ws_config = rate_limit_config.get("endpoints", {}).get("ws_chat", {})
        limit_str = ws_config.get("limit", "10/minute")

        # Parse limit (e.g., "10/minute")
        parts = limit_str.split("/")
        self.max_requests = int(parts[0])
        self.window_seconds = self._parse_window(parts[1])

        logger.info(
            f"WebSocket rate limiter initialized: {self.max_requests} requests per {parts[1]}"
        )

    def _parse_window(self, window_str: str) -> int:
        """Parse time window string to seconds."""
        window_str = window_str.lower()
        if window_str == "second":
            return 1
        elif window_str == "minute":
            return 60
        elif window_str == "hour":
            return 3600
        elif window_str == "day":
            return 86400
        else:
            # Default to minute
            return 60

    def _get_key(self, user_id: str) -> str:
        """Get cache key for user."""
        return f"ws_user:{user_id}"

    def check_rate_limit(self, user_id: str) -> tuple[bool, Optional[int]]:
        """
        Check if user is within rate limit.

        Args:
            user_id: User ID to check

        Returns:
            Tuple of (allowed, retry_after_seconds)
            - allowed: True if request is allowed
            - retry_after_seconds: Seconds to wait before retry (None if allowed)
        """
        key = self._get_key(user_id)
        current_time = time.time()

        # Get request history
        request_times = self.cache.get(key, [])

        # Remove expired entries
        window_start = current_time - self.window_seconds
        request_times = [t for t in request_times if t > window_start]

        # Check limit
        if len(request_times) >= self.max_requests:
            # Calculate retry after (seconds until oldest request expires)
            oldest_request = min(request_times)
            retry_after = int(oldest_request + self.window_seconds - current_time) + 1
            logger.warning(
                f"WebSocket rate limit exceeded for user {user_id}: "
                f"{len(request_times)}/{self.max_requests} requests in window"
            )
            return False, retry_after

        # Add current request
        request_times.append(current_time)

        # Update cache with expiry
        self.cache.set(key, request_times, expire=self.window_seconds)

        return True, None

    def reset_user_limit(self, user_id: str):
        """Reset rate limit for a user (admin function)."""
        key = self._get_key(user_id)
        self.cache.delete(key)
        logger.info(f"WebSocket rate limit reset for user {user_id}")

    def get_user_stats(self, user_id: str) -> dict:
        """
        Get rate limit stats for a user.

        Returns:
            Dict with current usage and limit info
        """
        key = self._get_key(user_id)
        current_time = time.time()

        # Get request history
        request_times = self.cache.get(key, [])

        # Remove expired entries
        window_start = current_time - self.window_seconds
        request_times = [t for t in request_times if t > window_start]

        return {
            "current_requests": len(request_times),
            "max_requests": self.max_requests,
            "window_seconds": self.window_seconds,
            "remaining_requests": max(0, self.max_requests - len(request_times)),
            "requests_allowed": len(request_times) < self.max_requests,
        }


# Global instance
_ws_limiter: Optional[WebSocketRateLimiter] = None


def get_ws_rate_limiter() -> WebSocketRateLimiter:
    """Get the global WebSocket rate limiter instance."""
    global _ws_limiter
    if _ws_limiter is None:
        _ws_limiter = WebSocketRateLimiter()
    return _ws_limiter
