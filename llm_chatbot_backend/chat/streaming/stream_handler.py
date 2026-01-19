"""Stream handler for token-by-token streaming."""
import logging
from typing import AsyncIterator
from langchain_core.messages import HumanMessage

logger = logging.getLogger(__name__)


class StreamHandler:
    """Handles streaming of LLM responses."""

    async def stream_agent_response(
        self,
        agent,
        messages: list,
        user_message: str
    ) -> AsyncIterator[str]:
        """
        Stream agent response token by token.

        Args:
            agent: LangGraph agent instance
            messages: Conversation history
            user_message: Current user message

        Yields:
            Response tokens as they're generated
        """
        try:
            # Prepare messages
            all_messages = messages + [HumanMessage(content=user_message)]

            # Stream response
            async for event in agent.astream_events(
                {"messages": all_messages},
                version="v1"
            ):
                # Extract tokens from events
                # Different event types emit different data structures
                if event["event"] == "on_chat_model_stream":
                    chunk = event.get("data", {}).get("chunk", {})
                    if hasattr(chunk, "content"):
                        content = chunk.content
                        if content:
                            yield content
                elif event["event"] == "on_llm_new_token":
                    token = event.get("data", {}).get("token", "")
                    if token:
                        yield token

        except Exception as e:
            logger.error(f"Error during streaming: {e}")
            yield f"\n\n[Error: {str(e)}]"

    async def stream_with_metadata(
        self,
        agent,
        messages: list,
        user_message: str
    ) -> AsyncIterator[dict]:
        """
        Stream agent response with metadata.

        Args:
            agent: LangGraph agent instance
            messages: Conversation history
            user_message: Current user message

        Yields:
            Dictionaries with type, content, and metadata
        """
        try:
            all_messages = messages + [HumanMessage(content=user_message)]

            async for event in agent.astream_events(
                {"messages": all_messages},
                version="v1"
            ):
                event_type = event.get("event")

                if event_type == "on_chat_model_stream":
                    chunk = event.get("data", {}).get("chunk", {})
                    if hasattr(chunk, "content") and chunk.content:
                        yield {
                            "type": "token",
                            "content": chunk.content
                        }

                elif event_type == "on_tool_start":
                    tool_name = event.get("data", {}).get("input", {}).get("name", "unknown")
                    yield {
                        "type": "tool_start",
                        "tool_name": tool_name
                    }

                elif event_type == "on_tool_end":
                    yield {
                        "type": "tool_end",
                        "content": str(event.get("data", {}).get("output", ""))
                    }

        except Exception as e:
            logger.error(f"Error during streaming: {e}")
            yield {
                "type": "error",
                "content": str(e)
            }


# Singleton instance
_stream_handler = None


def get_stream_handler() -> StreamHandler:
    """Get or create stream handler singleton."""
    global _stream_handler
    if _stream_handler is None:
        _stream_handler = StreamHandler()
    return _stream_handler
