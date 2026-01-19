"""HTTP streaming transport for remote MCP servers using MCP SDK."""
from typing import Any, Dict, Optional, List
import asyncio
import logging
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from llm_chatbot_backend.mcp.transports.base import BaseTransport
from llm_chatbot_backend.core.exceptions.exceptions import MCPConnectionError, MCPToolExecutionError

logger = logging.getLogger(__name__)


class StreamableHTTPTransport(BaseTransport):
    """Transport for HTTP streaming using MCP SDK (2025-03-26 spec)."""

    def __init__(self, config):
        super().__init__(config)
        self._session: Optional[ClientSession] = None
        self._read_stream = None
        self._write_stream = None
        self._context = None

    async def connect(self) -> None:
        """Establish streamable HTTP connection using MCP SDK."""
        if self._connected:
            return

        try:
            logger.info(f"Connecting to {self.config.name} at {self.config.endpoint}")

            # Create streamable HTTP client context using MCP SDK
            self._context = streamablehttp_client(
                self.config.endpoint,
                headers=self.config.headers if self.config.headers else None,
                timeout=10.0
            )

            # Enter context manager to get read/write streams
            self._read_stream, self._write_stream, get_session_id = await asyncio.wait_for(
                self._context.__aenter__(),
                timeout=10.0
            )

            # Create MCP client session
            self._session = ClientSession(self._read_stream, self._write_stream)
            await self._session.__aenter__()

            self._connected = True
            logger.info(f"Connected to {self.config.name} via streamable HTTP")

        except asyncio.TimeoutError:
            logger.error(f"Connection timeout for {self.config.name}")
            raise MCPConnectionError(f"Connection timeout for {self.config.name}")
        except Exception as e:
            logger.error(f"Failed to connect to {self.config.name}: {e}")
            raise MCPConnectionError(f"Failed to connect: {str(e)}")

    async def disconnect(self) -> None:
        """Close streamable HTTP connection."""
        if not self._connected:
            return

        try:
            if self._session:
                await self._session.__aexit__(None, None, None)
                self._session = None

            if self._context:
                await self._context.__aexit__(None, None, None)
                self._context = None

            self._connected = False
            logger.info(f"Disconnected from {self.config.name}")

        except Exception as e:
            logger.error(f"Error during disconnect from {self.config.name}: {e}")
            self._connected = False

    async def send_request(self, method: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """
        Send request via MCP session (not used directly, kept for base class compatibility).

        Note: This method is not used in practice. The server client layer accesses
        the session property directly and calls session.list_tools(), session.call_tool(), etc.
        """
        if not self._connected or not self._session:
            raise MCPConnectionError("Not connected")

        # This method exists for base class compatibility but is not used
        raise NotImplementedError("Use session property and MCP SDK methods directly")

    def is_connected(self) -> bool:
        """Check if currently connected."""
        return self._connected and self._session is not None

    @property
    def session(self) -> Optional[ClientSession]:
        """Get the underlying MCP client session."""
        return self._session
