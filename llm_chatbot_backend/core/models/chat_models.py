"""Chat-related Pydantic models."""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from llm_chatbot_backend.core.enums.transport_types import MessageRole


class ChatMessage(BaseModel):
    """A single chat message."""
    id: Optional[str] = None
    session_id: str
    role: MessageRole
    content: str
    tool_calls: Optional[List[str]] = None
    msg_metadata: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None


class TokenUsage(BaseModel):
    """Token usage and cost information."""
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost: float = 0.0


class ChatRequest(BaseModel):
    """Request to send a chat message."""
    message: str
    session_id: Optional[str] = None
    prompt_id: Optional[str] = None
    prompt_text: Optional[str] = None
    stream: bool = False


class ChatResponse(BaseModel):
    """Response from chat endpoint."""
    session_id: str
    message: ChatMessage
    token_usage: TokenUsage


class ModelConfigRequest(BaseModel):
    """Request to update LLM provider/model configuration."""
    provider: str
    model: str
    temperature: Optional[float] = None


class ModelConfigResponse(BaseModel):
    """Response after updating model configuration."""
    status: str
    provider: str
    model: str
    temperature: Optional[float] = None
