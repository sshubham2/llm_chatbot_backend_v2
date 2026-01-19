"""Prompt management endpoints."""
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.api.dependencies.auth_deps import get_current_user, get_db
from llm_chatbot_backend.core.models.db_models import User
from llm_chatbot_backend.chat.prompts.prompt_manager import get_prompt_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/prompts", tags=["prompts"])


# Request/Response models
class CreatePromptRequest(BaseModel):
    """Create custom prompt request."""
    name: str = Field(..., description="Prompt name")
    content: str = Field(..., description="Prompt content")
    is_public: bool = Field(False, description="Whether prompt is public")


class UpdatePromptRequest(BaseModel):
    """Update custom prompt request."""
    name: Optional[str] = Field(None, description="New prompt name")
    content: Optional[str] = Field(None, description="New prompt content")
    is_public: Optional[bool] = Field(None, description="New public status")


class PromptInfo(BaseModel):
    """Prompt information."""
    id: str
    name: str
    content: str
    is_public: bool
    usage_count: int
    created_at: str
    owner: str  # "me" or "other"


class SystemPromptInfo(BaseModel):
    """System prompt information."""
    name: str
    description: str
    prompt: str


@router.get("/system")
async def list_system_prompts(
    current_user: User = Depends(get_current_user)
):
    """
    List all available system prompts from configuration.

    Requires API key authentication.

    Args:
        current_user: Authenticated user

    Returns:
        List of system prompts
    """
    try:
        prompt_manager = get_prompt_manager()
        system_prompts = prompt_manager.list_system_prompts()

        return {
            "prompts": [
                SystemPromptInfo(**prompt)
                for prompt in system_prompts
            ]
        }

    except Exception as e:
        logger.error(f"Error listing system prompts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/custom")
async def list_custom_prompts(
    include_public: bool = True,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    List user's custom prompts.

    Requires API key authentication.

    Args:
        include_public: Whether to include public prompts from other users
        db: Database session
        current_user: Authenticated user

    Returns:
        List of custom prompts
    """
    try:
        prompt_manager = get_prompt_manager()
        prompts = await prompt_manager.list_custom_prompts(
            db=db,
            user_id=current_user.id,
            include_public=include_public
        )

        prompt_list = [
            PromptInfo(
                id=p.id,
                name=p.name,
                content=p.content,
                is_public=p.is_public,
                usage_count=p.usage_count,
                created_at=p.created_at.isoformat() if p.created_at else "",
                owner="me" if p.user_id == current_user.id else "other"
            )
            for p in prompts
        ]

        return {
            "prompts": prompt_list,
            "total": len(prompt_list)
        }

    except Exception as e:
        logger.error(f"Error listing custom prompts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/custom", status_code=201)
async def create_custom_prompt(
    request: CreatePromptRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new custom prompt.

    Requires API key authentication.

    Args:
        request: Prompt creation request
        db: Database session
        current_user: Authenticated user

    Returns:
        Created prompt information
    """
    try:
        prompt_manager = get_prompt_manager()
        prompt = await prompt_manager.create_custom_prompt(
            db=db,
            user_id=current_user.id,
            name=request.name,
            content=request.content,
            is_public=request.is_public
        )

        return PromptInfo(
            id=prompt.id,
            name=prompt.name,
            content=prompt.content,
            is_public=prompt.is_public,
            usage_count=prompt.usage_count,
            created_at=prompt.created_at.isoformat() if prompt.created_at else "",
            owner="me"
        )

    except Exception as e:
        logger.error(f"Error creating custom prompt: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/custom/{prompt_id}")
async def update_custom_prompt(
    prompt_id: str,
    request: UpdatePromptRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Update a custom prompt.

    Requires API key authentication. User must own the prompt.

    Args:
        prompt_id: Prompt ID
        request: Prompt update request
        db: Database session
        current_user: Authenticated user

    Returns:
        Updated prompt information
    """
    try:
        prompt_manager = get_prompt_manager()
        prompt = await prompt_manager.update_custom_prompt(
            db=db,
            prompt_id=prompt_id,
            user_id=current_user.id,
            name=request.name,
            content=request.content,
            is_public=request.is_public
        )

        if not prompt:
            raise HTTPException(
                status_code=404,
                detail="Prompt not found or unauthorized"
            )

        return PromptInfo(
            id=prompt.id,
            name=prompt.name,
            content=prompt.content,
            is_public=prompt.is_public,
            usage_count=prompt.usage_count,
            created_at=prompt.created_at.isoformat() if prompt.created_at else "",
            owner="me"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating custom prompt {prompt_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/custom/{prompt_id}")
async def delete_custom_prompt(
    prompt_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Delete a custom prompt.

    Requires API key authentication. User must own the prompt.

    Args:
        prompt_id: Prompt ID
        db: Database session
        current_user: Authenticated user

    Returns:
        Deletion confirmation
    """
    try:
        prompt_manager = get_prompt_manager()
        success = await prompt_manager.delete_custom_prompt(
            db=db,
            prompt_id=prompt_id,
            user_id=current_user.id
        )

        if not success:
            raise HTTPException(
                status_code=404,
                detail="Prompt not found or unauthorized"
            )

        return {
            "status": "deleted",
            "prompt_id": prompt_id
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting custom prompt {prompt_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/custom/{prompt_id}")
async def get_custom_prompt(
    prompt_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get a custom prompt by ID.

    Requires API key authentication.

    Args:
        prompt_id: Prompt ID
        db: Database session
        current_user: Authenticated user

    Returns:
        Prompt information
    """
    try:
        prompt_manager = get_prompt_manager()
        prompt = await prompt_manager.get_custom_prompt(
            db=db,
            prompt_id=prompt_id
        )

        if not prompt:
            raise HTTPException(status_code=404, detail="Prompt not found")

        # Check if user can access this prompt
        if not prompt.is_public and prompt.user_id != current_user.id:
            raise HTTPException(
                status_code=403,
                detail="Access denied to private prompt"
            )

        return PromptInfo(
            id=prompt.id,
            name=prompt.name,
            content=prompt.content,
            is_public=prompt.is_public,
            usage_count=prompt.usage_count,
            created_at=prompt.created_at.isoformat() if prompt.created_at else "",
            owner="me" if prompt.user_id == current_user.id else "other"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting custom prompt {prompt_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))
