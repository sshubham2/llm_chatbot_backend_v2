"""Enums for the chatbot application."""
from enum import Enum


class TransportType(str, Enum):
    """MCP transport types."""
    STDIO = "stdio"
    SSE = "sse"
    STREAMABLE_HTTP = "streamable_http"


class MessageRole(str, Enum):
    """Chat message roles."""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class SessionStatus(str, Enum):
    """Session status."""
    ACTIVE = "active"
    ARCHIVED = "archived"
    DELETED = "deleted"
