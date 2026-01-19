"""Prompt manager for system and custom user prompts."""
import logging
from typing import Optional, List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from llm_chatbot_backend.core.models.db_models import CustomPrompt
from config.settings import get_settings

logger = logging.getLogger(__name__)


class PromptManager:
    """Manages system prompts from config and custom user prompts from database."""

    def __init__(self):
        """Initialize prompt manager."""
        self.settings = get_settings()
        self.system_prompts = self.settings.system_prompts or {}

    def get_system_prompt(self, prompt_name: str = "default") -> Optional[str]:
        """
        Get a system prompt from configuration.

        Args:
            prompt_name: Name of the prompt (e.g., "default", "code_assistant")

        Returns:
            Prompt text or None if not found
        """
        try:
            prompt_data = self.system_prompts.get(prompt_name)

            if not prompt_data:
                logger.warning(f"System prompt '{prompt_name}' not found")
                return None

            # Handle different formats
            if isinstance(prompt_data, dict):
                prompt_text = prompt_data.get("prompt", "")
            else:
                prompt_text = str(prompt_data)

            return prompt_text

        except Exception as e:
            logger.error(f"Error loading system prompt '{prompt_name}': {e}")
            return None

    def list_system_prompts(self) -> List[Dict[str, Any]]:
        """
        List all available system prompts from configuration.

        Returns:
            List of prompt information dictionaries
        """
        prompts = []

        for name, prompt_data in self.system_prompts.items():
            if isinstance(prompt_data, dict):
                prompts.append({
                    "name": name,
                    "description": prompt_data.get("description", ""),
                    "prompt": prompt_data.get("prompt", ""),
                })
            else:
                prompts.append({
                    "name": name,
                    "description": "",
                    "prompt": str(prompt_data),
                })

        return prompts

    async def get_custom_prompt(
        self,
        db: AsyncSession,
        prompt_id: str
    ) -> Optional[CustomPrompt]:
        """
        Get a custom user prompt from database.

        Args:
            db: Database session
            prompt_id: Prompt ID

        Returns:
            CustomPrompt instance or None if not found
        """
        try:
            result = await db.execute(
                select(CustomPrompt).where(CustomPrompt.id == prompt_id)
            )
            return result.scalar_one_or_none()

        except Exception as e:
            logger.error(f"Error fetching custom prompt {prompt_id}: {e}")
            return None

    async def list_custom_prompts(
        self,
        db: AsyncSession,
        user_id: str,
        include_public: bool = True
    ) -> List[CustomPrompt]:
        """
        List custom prompts for a user.

        Args:
            db: Database session
            user_id: User ID
            include_public: Whether to include public prompts

        Returns:
            List of CustomPrompt instances
        """
        try:
            # Query user's own prompts
            query = select(CustomPrompt).where(CustomPrompt.user_id == user_id)

            if include_public:
                # Also include public prompts from other users
                public_query = select(CustomPrompt).where(
                    CustomPrompt.is_public == True,
                    CustomPrompt.user_id != user_id
                )

                # Execute both queries
                result = await db.execute(query)
                user_prompts = list(result.scalars().all())

                result = await db.execute(public_query)
                public_prompts = list(result.scalars().all())

                return user_prompts + public_prompts
            else:
                result = await db.execute(query)
                return list(result.scalars().all())

        except Exception as e:
            logger.error(f"Error listing custom prompts for user {user_id}: {e}")
            return []

    async def create_custom_prompt(
        self,
        db: AsyncSession,
        user_id: str,
        name: str,
        content: str,
        is_public: bool = False
    ) -> CustomPrompt:
        """
        Create a new custom prompt.

        Args:
            db: Database session
            user_id: User ID
            name: Prompt name
            content: Prompt content
            is_public: Whether prompt is public

        Returns:
            Created CustomPrompt instance
        """
        try:
            prompt = CustomPrompt(
                user_id=user_id,
                name=name,
                content=content,
                is_public=is_public
            )

            db.add(prompt)
            await db.commit()
            await db.refresh(prompt)

            logger.info(f"Created custom prompt: {prompt.id} for user {user_id}")
            return prompt

        except Exception as e:
            await db.rollback()
            logger.error(f"Error creating custom prompt: {e}")
            raise

    async def update_custom_prompt(
        self,
        db: AsyncSession,
        prompt_id: str,
        user_id: str,
        name: Optional[str] = None,
        content: Optional[str] = None,
        is_public: Optional[bool] = None
    ) -> Optional[CustomPrompt]:
        """
        Update a custom prompt.

        Args:
            db: Database session
            prompt_id: Prompt ID
            user_id: User ID (for ownership verification)
            name: New prompt name
            content: New prompt content
            is_public: New public status

        Returns:
            Updated CustomPrompt or None if not found/unauthorized
        """
        try:
            # Get prompt and verify ownership
            prompt = await self.get_custom_prompt(db, prompt_id)

            if not prompt or prompt.user_id != user_id:
                logger.warning(
                    f"User {user_id} attempted to update prompt {prompt_id} "
                    f"(not found or unauthorized)"
                )
                return None

            # Update fields
            if name is not None:
                prompt.name = name
            if content is not None:
                prompt.content = content
            if is_public is not None:
                prompt.is_public = is_public

            await db.commit()
            await db.refresh(prompt)

            logger.info(f"Updated custom prompt: {prompt_id}")
            return prompt

        except Exception as e:
            await db.rollback()
            logger.error(f"Error updating custom prompt {prompt_id}: {e}")
            raise

    async def delete_custom_prompt(
        self,
        db: AsyncSession,
        prompt_id: str,
        user_id: str
    ) -> bool:
        """
        Delete a custom prompt.

        Args:
            db: Database session
            prompt_id: Prompt ID
            user_id: User ID (for ownership verification)

        Returns:
            True if deleted, False if not found/unauthorized
        """
        try:
            # Get prompt and verify ownership
            prompt = await self.get_custom_prompt(db, prompt_id)

            if not prompt or prompt.user_id != user_id:
                logger.warning(
                    f"User {user_id} attempted to delete prompt {prompt_id} "
                    f"(not found or unauthorized)"
                )
                return False

            await db.delete(prompt)
            await db.commit()

            logger.info(f"Deleted custom prompt: {prompt_id}")
            return True

        except Exception as e:
            await db.rollback()
            logger.error(f"Error deleting custom prompt {prompt_id}: {e}")
            raise

    async def increment_usage(
        self,
        db: AsyncSession,
        prompt_id: str
    ) -> None:
        """
        Increment usage count for a custom prompt.

        Args:
            db: Database session
            prompt_id: Prompt ID
        """
        try:
            prompt = await self.get_custom_prompt(db, prompt_id)

            if prompt:
                prompt.usage_count += 1
                await db.commit()

        except Exception as e:
            logger.error(f"Error incrementing usage for prompt {prompt_id}: {e}")
            # Don't raise - usage tracking is not critical

    def get_prompt_text(
        self,
        prompt_name_or_content: str,
        custom_prompt: Optional[CustomPrompt] = None
    ) -> str:
        """
        Get prompt text from either system prompts or custom prompt.

        Args:
            prompt_name_or_content: System prompt name or direct prompt text
            custom_prompt: Optional custom prompt to use instead

        Returns:
            Prompt text
        """
        # Use custom prompt if provided
        if custom_prompt:
            return custom_prompt.content

        # Try to get from system prompts
        system_prompt = self.get_system_prompt(prompt_name_or_content)

        if system_prompt:
            return system_prompt

        # Fallback: treat as direct prompt text
        return prompt_name_or_content


# Singleton instance
_prompt_manager: Optional[PromptManager] = None


def get_prompt_manager() -> PromptManager:
    """Get or create prompt manager singleton."""
    global _prompt_manager
    if _prompt_manager is None:
        _prompt_manager = PromptManager()
    return _prompt_manager
