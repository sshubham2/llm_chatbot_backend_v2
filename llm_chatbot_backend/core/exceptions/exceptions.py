"""Custom exception classes for the chatbot application."""


class ChatbotException(Exception):
    """Base exception for chatbot."""
    pass


class MCPException(ChatbotException):
    """MCP-related exceptions."""
    pass


class MCPConnectionError(MCPException):
    """Failed to connect to MCP server."""
    pass


class MCPToolExecutionError(MCPException):
    """Tool execution failed."""
    pass


class ConfigurationError(ChatbotException):
    """Configuration is invalid."""
    pass


class DatabaseError(ChatbotException):
    """Database operation failed."""
    pass


class SessionNotFoundError(ChatbotException):
    """Session does not exist."""
    pass


class UserNotFoundError(ChatbotException):
    """User does not exist."""
    pass


class APIKeyInvalidError(ChatbotException):
    """API key is invalid or expired."""
    pass


class AuthenticationError(ChatbotException):
    """Authentication failed."""
    pass


class ContextLimitExceededError(ChatbotException):
    """Context limit exceeded."""
    pass


class ModelNotFoundError(ChatbotException):
    """LLM model not found in config."""
    pass


class PromptNotFoundError(ChatbotException):
    """Prompt not found."""
    pass
