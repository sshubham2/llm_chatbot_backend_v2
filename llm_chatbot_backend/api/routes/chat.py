"""Chat endpoints."""
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.api.dependencies.auth_deps import get_current_user, get_db
from llm_chatbot_backend.core.models.db_models import User
from llm_chatbot_backend.chat.chat_service import get_chat_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])


# Request/Response models
class ChatRequest(BaseModel):
    """Chat message request."""
    message: str = Field(..., description="User message")
    session_id: Optional[str] = Field(None, description="Existing session ID")
    custom_prompt_id: Optional[str] = Field(None, description="Custom prompt ID")
    provider: Optional[str] = Field(None, description="LLM provider override")
    model: Optional[str] = Field(None, description="Model override")
    temperature: Optional[float] = Field(None, description="Temperature override", ge=0.0, le=2.0)


class ChatResponse(BaseModel):
    """Chat message response."""
    session_id: str
    message: str
    message_id: str
    token_usage: dict
    context_stats: dict
    provider: str
    model: str


class ModelConfigRequest(BaseModel):
    """Update model configuration request."""
    provider: str = Field(..., description="LLM provider (openai, anthropic, google, ollama)")
    model: str = Field(..., description="Model name")
    temperature: Optional[float] = Field(None, description="Temperature", ge=0.0, le=2.0)


class ModelConfigResponse(BaseModel):
    """Model configuration response."""
    status: str
    provider: str
    model: str
    temperature: Optional[float] = None


@router.post("/", response_model=ChatResponse)
async def send_message(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Send a message and get a response.

    Requires API key authentication.

    Args:
        request: Chat request with message and optional parameters
        db: Database session
        current_user: Authenticated user

    Returns:
        Chat response with AI message and metadata
    """
    try:
        chat_service = get_chat_service()

        result = await chat_service.send_message(
            db=db,
            user=current_user,
            message=request.message,
            session_id=request.session_id,
            custom_prompt_id=request.custom_prompt_id,
            provider=request.provider,
            model=request.model,
            temperature=request.temperature
        )

        return ChatResponse(**result)

    except Exception as e:
        logger.error(f"Error in send_message: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/config", response_model=ModelConfigResponse)
async def update_model_config(
    request: ModelConfigRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Update LLM provider and model configuration at runtime.

    This allows switching between different providers and models
    without restarting the application.

    Requires API key authentication.

    Args:
        request: Model configuration request
        current_user: Authenticated user

    Returns:
        Updated configuration confirmation
    """
    try:
        from llm_chatbot_backend.chat.llm.model_factory import get_model_factory

        model_factory = get_model_factory()

        # Validate by attempting to create the LLM
        llm = model_factory.create_llm(
            provider=request.provider,
            model=request.model,
            temperature=request.temperature
        )

        logger.info(
            f"User {current_user.id} updated model config: "
            f"{request.provider}/{request.model}"
        )

        return ModelConfigResponse(
            status="updated",
            provider=request.provider,
            model=request.model,
            temperature=request.temperature
        )

    except Exception as e:
        logger.error(f"Error updating model config: {e}")
        raise HTTPException(
            status_code=400,
            detail=f"Failed to update model configuration: {str(e)}"
        )


@router.get("/config")
async def get_model_config(current_user: User = Depends(get_current_user)):
    """
    Get current LLM configuration.

    Requires API key authentication.

    Args:
        current_user: Authenticated user

    Returns:
        Current model configuration
    """
    from llm_chatbot_backend.chat.llm.model_factory import get_model_factory

    model_factory = get_model_factory()
    config = model_factory.get_current_config()

    return {
        "provider": config["provider"],
        "model": config["model"],
        "temperature": config["temperature"]
    }
