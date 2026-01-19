"""Base transport interface for MCP."""
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from llm_chatbot_backend.core.models.mcp_models import MCPServerConfig


class BaseTransport(ABC):
    """Abstract base class for MCP transports."""

    def __init__(self, config: MCPServerConfig):
        self.config = config
        self._connected = False

    @abstractmethod
    def is_connected(self) -> bool:
        """Check if transport is connected."""
        pass

    @abstractmethod
    async def connect(self) -> None:
        """Establish connection to MCP server."""
        pass

    @abstractmethod
    async def disconnect(self) -> None:
        """Close connection to MCP server."""
        pass

    @abstractmethod
    async def send_request(self, method: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """
        Send a request to the MCP server.

        Note: This method exists for base class compatibility but is not used in practice.
        The server client layer accesses the session property directly.
        """
        pass

    @property
    @abstractmethod
    def session(self) -> Optional[Any]:
        """Get the underlying MCP client session."""
        pass
