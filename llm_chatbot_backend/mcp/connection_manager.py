"""MCP Connection Manager - orchestrates multiple MCP servers."""
import logging
from typing import List, Dict, Optional,Any
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.core.models.mcp_models import MCPServerConfig, MCPToolInfo, MCPServerStatus
from llm_chatbot_backend.mcp.server_client import MCPServerClient
from llm_chatbot_backend.chat.storage.mcp_access_store import MCPAccessStore
from llm_chatbot_backend.chat.storage.group_store import GroupStore
from llm_chatbot_backend.core.models.db_models import User
from config.settings import get_settings

logger = logging.getLogger(__name__)


class MCPConnectionManager:
    """Manages connections to multiple MCP servers."""

    def __init__(self):
        self.servers: Dict[str, MCPServerClient] = {}
        self.settings = get_settings()

    async def initialize(self) -> None:
        """Initialize connections to all enabled MCP servers."""
        logger.info("Initializing MCP connections...")

        for server_config_dict in self.settings.mcp_servers:
            if not server_config_dict.get("enabled", True):
                logger.info(f"Skipping disabled server: {server_config_dict['id']}")
                continue

            try:
                config = MCPServerConfig(**server_config_dict)
                client = MCPServerClient(config)

                # Attempt connection
                success = await client.connect()
                if success:
                    self.servers[config.id] = client
                    logger.info(f"Successfully connected to {config.name}")
                else:
                    logger.warning(f"Failed to connect to {config.name}")

            except Exception as e:
                logger.error(f"Error initializing {server_config_dict['id']}: {e}")

        total_tools = sum(len(client.tools) for client in self.servers.values())
        logger.info(f"MCP initialization complete. {len(self.servers)} servers, {total_tools} tools available")

    async def shutdown(self) -> None:
        """Disconnect from all servers."""
        logger.info("Shutting down MCP connections...")
        for client in self.servers.values():
            try:
                await client.disconnect()
            except Exception as e:
                logger.error(f"Error disconnecting from {client.config.name}: {e}")
        self.servers.clear()
        logger.info("All MCP connections closed")

    def get_all_tools(self) -> List[MCPToolInfo]:
        """Get all available tools from all connected servers."""
        tools = []
        for client in self.servers.values():
            tools.extend(client.tools)
        return tools

    def get_server_statuses(self) -> List[MCPServerStatus]:
        """Get status of all servers."""
        return [client.get_status() for client in self.servers.values()]

    async def call_tool(self, tool_name: str, arguments: Dict) -> Any:
        """
        Call a tool on the appropriate server.

        Args:
            tool_name: Tool name in format "server_id::tool_name"
            arguments: Tool arguments

        Returns:
            Tool execution result

        Raises:
            ValueError: If tool name format is invalid or server not found
        """
        # Extract server ID from tool name (format: "server_id::tool_name")
        if "::" not in tool_name:
            raise ValueError(f"Invalid tool name format: {tool_name}. Expected 'server_id::tool_name'")

        server_id, _ = tool_name.split("::", 1)

        if server_id not in self.servers:
            raise ValueError(f"Server {server_id} not connected")

        return await self.servers[server_id].call_tool(tool_name, arguments)

    async def reconnect_server(self, server_id: str) -> bool:
        """
        Attempt to reconnect to a specific server.

        Args:
            server_id: ID of the server to reconnect

        Returns:
            True if reconnection successful, False otherwise
        """
        if server_id not in self.servers:
            logger.warning(f"Server {server_id} not found")
            return False

        client = self.servers[server_id]

        try:
            # Disconnect first
            await client.disconnect()

            # Reconnect
            success = await client.connect()

            if success:
                logger.info(f"Successfully reconnected to {client.config.name}")
            else:
                logger.warning(f"Failed to reconnect to {client.config.name}")

            return success

        except Exception as e:
            logger.error(f"Error reconnecting to {client.config.name}: {e}")
            return False

    async def connect_server(self, server_id: str) -> bool:
        """
        Connect to a server (useful for enabling a disabled server).

        Args:
            server_id: ID of the server to connect

        Returns:
            True if connection successful, False otherwise
        """
        # Check if already connected
        if server_id in self.servers:
            logger.info(f"Server {server_id} already connected")
            return True

        # Find server config
        server_config_dict = None
        for config_dict in self.settings.mcp_servers:
            if config_dict.get("id") == server_id:
                server_config_dict = config_dict
                break

        if not server_config_dict:
            logger.warning(f"Server {server_id} not found in configuration")
            return False

        try:
            config = MCPServerConfig(**server_config_dict)
            client = MCPServerClient(config)

            # Attempt connection
            success = await client.connect()
            if success:
                self.servers[config.id] = client
                logger.info(f"Successfully connected to {config.name}")
                return True
            else:
                logger.warning(f"Failed to connect to {config.name}")
                return False

        except Exception as e:
            logger.error(f"Error connecting to {server_id}: {e}")
            return False

    async def disconnect_server(self, server_id: str) -> bool:
        """
        Disconnect from a specific server.

        Args:
            server_id: ID of the server to disconnect

        Returns:
            True if disconnection successful, False otherwise
        """
        if server_id not in self.servers:
            logger.warning(f"Server {server_id} not found or already disconnected")
            return False

        client = self.servers[server_id]

        try:
            await client.disconnect()
            del self.servers[server_id]
            logger.info(f"Disconnected from {client.config.name}")
            return True

        except Exception as e:
            logger.error(f"Error disconnecting from {client.config.name}: {e}")
            return False

    def get_server(self, server_id: str) -> Optional[MCPServerClient]:
        """Get a specific server client by ID."""
        return self.servers.get(server_id)

    def get_all_server_configs(self) -> List[MCPServerStatus]:
        """
        Get status of all servers (including disabled ones).

        Returns:
            List of server statuses including both connected and disconnected servers
        """
        statuses = []

        for server_config_dict in self.settings.mcp_servers:
            server_id = server_config_dict.get("id")
            enabled = server_config_dict.get("enabled", True)
            transport = server_config_dict.get("transport", "unknown")

            # If server is connected, get its actual status
            if server_id in self.servers:
                status = self.servers[server_id].get_status()
                # Update the enabled flag from config
                status.enabled = enabled
                status.transport = transport
                statuses.append(status)
            else:
                # Server is not connected (disabled or failed)
                statuses.append(MCPServerStatus(
                    server_id=server_id,
                    name=server_config_dict.get("name", server_id),
                    transport=transport,
                    enabled=enabled,
                    connected=False,
                    tool_count=0,
                    error=None if not enabled else "Not connected"
                ))

        return statuses

    async def get_accessible_servers(
        self,
        db: AsyncSession,
        user: User
    ) -> List[MCPServerStatus]:
        """
        Get servers accessible to a specific user.

        Access resolution priority:
        1. Admin users → All servers
        2. User's direct grants → Explicit user-level access
        3. User's group grants → Access via group membership
        4. Public servers → Default access for authenticated users

        Args:
            db: Database session
            user: User to check access for

        Returns:
            List of server statuses the user can access
        """
        all_servers = self.get_all_server_configs()
        accessible_servers = []

        # Admin users can access all servers
        if user.is_admin:
            return all_servers

        # Get user's explicit server grants
        access_store = MCPAccessStore()
        user_grants = await access_store.list_user_servers(db, user.id, include_expired=False)
        granted_server_ids = {grant.server_id for grant in user_grants}

        # Get user's group-based server access
        group_store = GroupStore()
        group_granted_server_ids = set(
            await group_store.get_user_server_access_via_groups(db, user.id, include_expired=False)
        )

        # Combine direct grants and group grants
        all_granted_server_ids = granted_server_ids | group_granted_server_ids

        # Filter servers based on access level
        for server_status in all_servers:
            server_config = self._get_server_config(server_status.server_id)
            if not server_config:
                continue

            access_level = server_config.get("access_level", "public")

            # Check access
            if access_level == "public":
                accessible_servers.append(server_status)
            elif access_level == "restricted":
                # Check if user has explicit grant OR group grant
                if server_status.server_id in all_granted_server_ids:
                    accessible_servers.append(server_status)

        return accessible_servers

    def _get_server_config(self, server_id: str) -> Optional[Dict]:
        """Get server config dictionary by ID."""
        for server_config in self.settings.mcp_servers:
            if server_config.get("id") == server_id:
                return server_config
        return None


# Singleton instance
_connection_manager: Optional[MCPConnectionManager] = None


def get_mcp_manager() -> MCPConnectionManager:
    """Get or create MCP connection manager singleton."""
    global _connection_manager
    if _connection_manager is None:
        _connection_manager = MCPConnectionManager()
    return _connection_manager
