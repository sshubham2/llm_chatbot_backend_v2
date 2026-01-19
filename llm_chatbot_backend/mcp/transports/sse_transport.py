"""SSE transport for remote MCP servers."""
from typing import Any, Dict, Optional
from llm_chatbot_backend.mcp.transports.base import BaseTransport
from llm_chatbot_backend.core.exceptions.exceptions import MCPConnectionError
import logging

logger = logging.getLogger(__name__)


class SSETransport(BaseTransport):
    """Transport for Server-Sent Events (SSE)."""

    def __init__(self, config):
        super().__init__(config)
        self._session = None

    async def connect(self) -> None:
        """Connect to SSE endpoint."""
        # TODO: Implement SSE connection when needed
        # SSE is less commonly used for MCP servers
        logger.warning(f"SSE transport not yet implemented for {self.config.name}")
        raise NotImplementedError("SSE transport not yet implemented")

    async def disconnect(self) -> None:
        """Close SSE connection."""
        self._connected = False
        self._session = None
        logger.info(f"Disconnected from {self.config.name}")

    async def send_request(self, method: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """Send request via SSE (not implemented)."""
        raise NotImplementedError("SSE transport not yet implemented")

    def is_connected(self) -> bool:
        """Check if currently connected."""
        return self._connected and self._session is not None

    @property
    def session(self) -> Optional[Any]:
        """Get the underlying MCP client session."""
        return self._session
