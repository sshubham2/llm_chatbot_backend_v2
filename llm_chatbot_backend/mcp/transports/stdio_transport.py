"""Stdio transport for local MCP servers."""
import asyncio
from typing import Any, Dict, Optional, List
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from llm_chatbot_backend.mcp.transports.base import BaseTransport
from llm_chatbot_backend.core.exceptions.exceptions import MCPConnectionError, MCPToolExecutionError
import logging

logger = logging.getLogger(__name__)


class StdioTransport(BaseTransport):
    """Transport for local process communication via stdio."""

    def __init__(self, config):
        super().__init__(config)
        self._session: Optional[ClientSession] = None
        self._read = None
        self._write = None
        self._read_stream = None
        self._write_stream = None

    async def connect(self) -> None:
        """Start local process and establish stdio connection."""
        try:
            server_params = StdioServerParameters(
                command=self.config.endpoint,
                args=self.config.args or [],
                env=self.config.env
            )

            # Create stdio client
            stdio_transport = await stdio_client(server_params)
            self._read_stream = stdio_transport.read
            self._write_stream = stdio_transport.write

            # Create session
            self._session = ClientSession(self._read_stream, self._write_stream)

            # Initialize the session
            await self._session.initialize()

            self._connected = True
            logger.info(f"Connected to {self.config.name} via stdio")

        except Exception as e:
            logger.error(f"Failed to connect to {self.config.name}: {e}")
            raise MCPConnectionError(f"Failed to connect to {self.config.name}: {str(e)}")

    async def disconnect(self) -> None:
        """Close the stdio connection."""
        if self._session:
            try:
                await self._session.__aexit__(None, None, None)
            except Exception as e:
                logger.error(f"Error disconnecting from {self.config.name}: {e}")
            finally:
                self._connected = False
                self._session = None
                logger.info(f"Disconnected from {self.config.name}")

    async def send_request(self, method: str, params: Optional[Dict[str, Any]] = None) -> Any:
        """
        Send request via MCP session (not used directly, kept for base class compatibility).

        Note: This method is not used in practice. The server client layer accesses
        the session property directly and calls session.list_tools(), session.call_tool(), etc.
        """
        if not self._session:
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
