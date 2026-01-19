"""MCP server management endpoints."""
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.api.dependencies.auth_deps import get_current_user, get_db
from llm_chatbot_backend.core.models.db_models import User
from llm_chatbot_backend.mcp.connection_manager import get_mcp_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/mcp", tags=["mcp"])


# Response models
class MCPServerInfo(BaseModel):
    """MCP server information."""
    server_id: str
    name: str
    transport: str
    enabled: bool
    connected: bool
    tool_count: int
    error: Optional[str] = None


class MCPToolInfo(BaseModel):
    """MCP tool information."""
    name: str
    description: str
    server_id: str
    parameters: dict


@router.get("/servers")
async def list_mcp_servers(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List MCP servers accessible to the current user.

    Returns only servers the user has access to based on:
    - Public servers (access_level: public)
    - Restricted servers with explicit grants (access_level: restricted)
    - All servers if user is admin

    Requires API key authentication.

    Args:
        db: Database session
        current_user: Authenticated user

    Returns:
        List of accessible MCP server statuses
    """
    try:
        mcp_manager = get_mcp_manager()

        # Get servers accessible to this user
        server_statuses = await mcp_manager.get_accessible_servers(db, current_user)

        servers = [
            MCPServerInfo(
                server_id=s.server_id,
                name=s.name,
                transport=s.transport,
                enabled=s.enabled,
                connected=s.connected,
                tool_count=s.tool_count,
                error=s.error
            )
            for s in server_statuses
        ]

        return {
            "servers": servers,
            "total": len(servers),
            "connected": sum(1 for s in servers if s.connected),
            "enabled": sum(1 for s in servers if s.enabled)
        }

    except Exception as e:
        logger.error(f"Error listing MCP servers: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tools")
async def list_mcp_tools(
    current_user: User = Depends(get_current_user)
):
    """
    List all available MCP tools from all connected servers.

    Requires API key authentication.

    Args:
        current_user: Authenticated user

    Returns:
        List of available MCP tools
    """
    try:
        mcp_manager = get_mcp_manager()
        mcp_tools = mcp_manager.get_all_tools()

        tools = [
            MCPToolInfo(
                name=t.name,
                description=t.description,
                server_id=t.server_id,
                parameters=t.parameters
            )
            for t in mcp_tools
        ]

        return {
            "tools": tools,
            "total": len(tools)
        }

    except Exception as e:
        logger.error(f"Error listing MCP tools: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/servers/{server_id}/reconnect")
async def reconnect_mcp_server(
    server_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Reconnect to a specific MCP server.

    Requires API key authentication.

    Args:
        server_id: Server ID to reconnect
        current_user: Authenticated user

    Returns:
        Reconnection status
    """
    try:
        mcp_manager = get_mcp_manager()
        success = await mcp_manager.reconnect_server(server_id)

        if not success:
            raise HTTPException(
                status_code=404,
                detail=f"Server {server_id} not found or reconnection failed"
            )

        return {
            "status": "reconnected",
            "server_id": server_id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error reconnecting to server {server_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/servers/{server_id}/connect")
async def connect_mcp_server(
    server_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Connect to a specific MCP server (useful for enabling disabled servers).

    Requires API key authentication.

    Args:
        server_id: Server ID to connect
        current_user: Authenticated user

    Returns:
        Connection status
    """
    try:
        mcp_manager = get_mcp_manager()
        success = await mcp_manager.connect_server(server_id)

        if not success:
            raise HTTPException(
                status_code=404,
                detail=f"Server {server_id} not found or connection failed"
            )

        return {
            "status": "connected",
            "server_id": server_id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error connecting to server {server_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/servers/{server_id}/disconnect")
async def disconnect_mcp_server(
    server_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Disconnect from a specific MCP server.

    Requires API key authentication.

    Args:
        server_id: Server ID to disconnect
        current_user: Authenticated user

    Returns:
        Disconnection status
    """
    try:
        mcp_manager = get_mcp_manager()
        success = await mcp_manager.disconnect_server(server_id)

        if not success:
            raise HTTPException(
                status_code=404,
                detail=f"Server {server_id} not found or already disconnected"
            )

        return {
            "status": "disconnected",
            "server_id": server_id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error disconnecting from server {server_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/servers/{server_id}")
async def get_mcp_server(
    server_id: str,
    current_user: User = Depends(get_current_user)
):
    """
    Get detailed information about a specific MCP server.

    Requires API key authentication.

    Args:
        server_id: Server ID
        current_user: Authenticated user

    Returns:
        Server details including tools
    """
    try:
        mcp_manager = get_mcp_manager()
        server_client = mcp_manager.get_server(server_id)

        if not server_client:
            raise HTTPException(
                status_code=404,
                detail=f"Server {server_id} not found"
            )

        status = server_client.get_status()
        tools = [
            MCPToolInfo(
                name=t.name,
                description=t.description,
                server_id=t.server_id,
                parameters=t.parameters
            )
            for t in server_client.tools
        ]

        return {
            "server": MCPServerInfo(
                server_id=status.server_id,
                name=status.name,
                transport=status.transport,
                enabled=status.enabled,
                connected=status.connected,
                tool_count=status.tool_count,
                error=status.error
            ),
            "tools": tools
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting server {server_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))
