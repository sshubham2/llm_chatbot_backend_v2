"""Context management with progressive summarization."""
import logging
from typing import List, Dict, Tuple, Optional
from llm_chatbot_backend.chat.context.token_counter import TokenCounter
from llm_chatbot_backend.core.models.db_models import Message
from config.settings import get_settings

logger = logging.getLogger(__name__)


class ContextManager:
    """Manages conversation context with automatic compression."""

    def __init__(self):
        self.settings = get_settings()
        self.token_counter = TokenCounter()
        self.context_config = self.settings.context_config

    def should_compress(
        self,
        messages: List[Message],
        provider: str,
        model: str
    ) -> bool:
        """
        Check if context compression is needed.

        Args:
            messages: List of messages in the conversation
            provider: LLM provider name
            model: Model name

        Returns:
            True if compression should be triggered
        """
        if not self.context_config or not self.context_config.compression["enabled"]:
            return False

        if not messages:
            return False

        # Get model context limit
        context_limit = self.settings.get_model_context_limit(provider, model)

        # Count tokens in messages
        message_dicts = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
        total_tokens = self.token_counter.count_messages_tokens(message_dicts, model)

        # Calculate threshold
        trigger_percent = self.context_config.compression["trigger_at_percent"]
        threshold = context_limit * (trigger_percent / 100)

        logger.debug(
            f"Context: {total_tokens}/{context_limit} tokens "
            f"({total_tokens/context_limit*100:.1f}%)"
        )

        return total_tokens >= threshold

    def compress_context(
        self,
        messages: List[Message]
    ) -> Tuple[List[Message], str]:
        """
        Compress context by summarizing older messages.

        This is a simple compression strategy that:
        1. Keeps the most recent N messages
        2. Optionally keeps messages with tool calls
        3. Creates a summary of the removed messages

        Args:
            messages: All messages in the conversation

        Returns:
            Tuple of (compressed_messages, summary_text)
        """
        if not self.context_config:
            return messages, ""

        preserve_count = self.context_config.compression["preserve_recent_messages"]
        preserve_tool_calls = self.context_config.compression["preserve_tool_calls"]

        if len(messages) <= preserve_count:
            return messages, ""

        # Split messages into old and recent
        old_messages = messages[:-preserve_count]
        recent_messages = messages[-preserve_count:]

        # If preserve_tool_calls, keep messages with tool calls
        if preserve_tool_calls:
            tool_messages = [msg for msg in old_messages if msg.tool_calls]
            non_tool_messages = [msg for msg in old_messages if not msg.tool_calls]

            # Keep tool messages and compress non-tool messages
            old_messages = non_tool_messages
            recent_messages = tool_messages + recent_messages

        # Create summary text
        summary_parts = []
        for msg in old_messages:
            # Truncate each message to 200 chars for the summary
            content_preview = msg.content[:200]
            if len(msg.content) > 200:
                content_preview += "..."
            summary_parts.append(f"{msg.role}: {content_preview}")

        summary_text = "\n".join(summary_parts)

        logger.info(
            f"Compressed {len(old_messages)} messages, "
            f"preserved {len(recent_messages)} recent messages"
        )

        return recent_messages, summary_text

    async def create_summary(
        self,
        messages: List[Message],
        llm: Optional[object] = None
    ) -> str:
        """
        Use an LLM to create a concise summary of messages.

        This is more sophisticated than simple truncation.
        Requires a separate LLM call.

        Args:
            messages: Messages to summarize
            llm: LLM instance to use for summarization

        Returns:
            Summary text
        """
        if not self.context_config or not self.context_config.summarization["enabled"]:
            return ""

        if not messages or not llm:
            return ""

        # Format messages for summarization
        conversation_text = "\n".join([
            f"{msg.role}: {msg.content}"
            for msg in messages
        ])

        # Get summarization prompt
        prompt_template = self.context_config.summarization["prompt_template"]
        prompt = prompt_template.format(messages=conversation_text)

        try:
            # Call LLM to generate summary
            response = await llm.ainvoke(prompt)

            # Extract content from response
            if hasattr(response, 'content'):
                summary = response.content
            else:
                summary = str(response)

            logger.info(f"Created LLM-based summary of {len(messages)} messages")
            return summary

        except Exception as e:
            logger.error(f"Failed to create summary: {e}")
            return ""

    def get_context_stats(
        self,
        messages: List[Message],
        provider: str,
        model: str
    ) -> Dict[str, any]:
        """
        Get statistics about the current context.

        Args:
            messages: Current messages
            provider: LLM provider
            model: Model name

        Returns:
            Dictionary with context statistics
        """
        if not messages:
            return {
                "message_count": 0,
                "token_count": 0,
                "context_limit": 0,
                "usage_percent": 0.0,
                "should_compress": False
            }

        message_dicts = [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
        token_count = self.token_counter.count_messages_tokens(message_dicts, model)
        context_limit = self.settings.get_model_context_limit(provider, model)
        usage_percent = (token_count / context_limit * 100) if context_limit > 0 else 0

        return {
            "message_count": len(messages),
            "token_count": token_count,
            "context_limit": context_limit,
            "usage_percent": round(usage_percent, 2),
            "should_compress": self.should_compress(messages, provider, model)
        }
