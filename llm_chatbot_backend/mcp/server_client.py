"""MCP Server Client - manages connection to a single MCP server."""
import logging
from typing import Optional, List, Dict, Any
from llm_chatbot_backend.core.models.mcp_models import MCPServerConfig, MCPToolInfo, MCPServerStatus
from llm_chatbot_backend.core.enums.transport_types import TransportType
from llm_chatbot_backend.mcp.transports.base import BaseTransport
from llm_chatbot_backend.mcp.transports.stdio_transport import StdioTransport
from llm_chatbot_backend.mcp.transports.sse_transport import SSETransport
from llm_chatbot_backend.mcp.transports.streamable_http_transport import StreamableHTTPTransport
from llm_chatbot_backend.core.exceptions.exceptions import MCPConnectionError

logger = logging.getLogger(__name__)


class MCPServerClient:
    """Manages connection to a single MCP server."""

    def __init__(self, config: MCPServerConfig):
        self.config = config
        self.transport: Optional[BaseTransport] = None
        self.tools: List[MCPToolInfo] = []
        self._last_error: Optional[str] = None

    async def connect(self) -> bool:
        """Connect to the MCP server."""
        try:
            # Create appropriate transport
            if self.config.transport == TransportType.STDIO:
                self.transport = StdioTransport(self.config)
            elif self.config.transport == TransportType.SSE:
                self.transport = SSETransport(self.config)
            elif self.config.transport == TransportType.STREAMABLE_HTTP:
                self.transport = StreamableHTTPTransport(self.config)
            else:
                raise ValueError(f"Unknown transport type: {self.config.transport}")

            # Connect
            await self.transport.connect()

            # Discover tools
            await self.discover_tools()

            logger.info(f"Connected to {self.config.name}, discovered {len(self.tools)} tools")
            self._last_error = None
            return True

        except Exception as e:
            self._last_error = str(e)
            logger.error(f"Failed to connect to {self.config.name}: {e}")
            return False

    async def disconnect(self) -> None:
        """Disconnect from the server."""
        if self.transport:
            try:
                await self.transport.disconnect()
            except Exception as e:
                logger.error(f"Error disconnecting from {self.config.name}: {e}")
            finally:
                self.transport = None
                self.tools = []

    async def discover_tools(self) -> None:
        """Discover available tools from the server."""
        if not self.transport or not self.transport.is_connected():
            raise MCPConnectionError("Not connected")

        try:
            # Get the MCP SDK session from transport
            session = self.transport.session
            if not session:
                raise MCPConnectionError("Session not available")

            # Call list_tools via MCP SDK
            result = await session.list_tools()

            # Convert to our model
            self.tools = []
            for tool in result.tools:
                tool_info = MCPToolInfo(
                    name=f"{self.config.id}::{tool.name}",
                    description=tool.description or '',
                    server_id=self.config.id,
                    parameters=tool.inputSchema or {}
                )
                self.tools.append(tool_info)

            logger.info(f"Discovered {len(self.tools)} tools from {self.config.name}")

        except Exception as e:
            logger.error(f"Failed to discover tools from {self.config.name}: {e}")
            self._last_error = str(e)
            self.tools = []

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        """Execute a tool."""
        if not self.transport or not self.transport.is_connected():
            raise MCPConnectionError("Not connected")

        # Strip server prefix if present
        if "::" in tool_name:
            tool_name = tool_name.split("::", 1)[1]

        try:
            # Get the MCP SDK session from transport
            session = self.transport.session
            if not session:
                raise MCPConnectionError("Session not available")

            # Call tool via MCP SDK
            result = await session.call_tool(tool_name, arguments)
            return {"result": result}
        except Exception as e:
            logger.error(f"Failed to call tool {tool_name}: {e}")
            self._last_error = str(e)
            raise

    def get_status(self) -> MCPServerStatus:
        """Get current server status."""
        return MCPServerStatus(
            server_id=self.config.id,
            name=self.config.name,
            transport=str(self.config.transport.value),
            enabled=self.config.enabled,
            connected=self.transport.is_connected() if self.transport else False,
            tool_count=len(self.tools),
            error=self._last_error
        )
