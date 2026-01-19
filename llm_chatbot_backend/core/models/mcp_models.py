"""MCP-related Pydantic models."""
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from llm_chatbot_backend.core.enums.transport_types import TransportType


class MCPServerConfig(BaseModel):
    """Configuration for an MCP server."""
    id: str
    name: str
    transport: TransportType
    endpoint: str
    args: Optional[List[str]] = None
    env: Optional[Dict[str, str]] = None
    headers: Optional[Dict[str, str]] = None
    enabled: bool = True


class MCPToolInfo(BaseModel):
    """Information about an MCP tool."""
    name: str
    description: str
    server_id: str
    parameters: Dict[str, Any]


class MCPServerStatus(BaseModel):
    """Status of an MCP server."""
    server_id: str
    name: str
    transport: str
    enabled: bool
    connected: bool
    tool_count: int
    last_ping: Optional[str] = None
    error: Optional[str] = None
