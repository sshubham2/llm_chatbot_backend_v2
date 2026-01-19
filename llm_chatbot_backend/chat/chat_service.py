"""Main chat service orchestrator."""
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from llm_chatbot_backend.core.models.db_models import Session as ChatSession, Message, User
from llm_chatbot_backend.core.models.chat_models import ChatMessage, TokenUsage
from llm_chatbot_backend.core.enums.transport_types import MessageRole, SessionStatus
from llm_chatbot_backend.chat.storage.session_store import SessionStore
from llm_chatbot_backend.chat.storage.message_store import MessageStore
from llm_chatbot_backend.chat.llm.model_factory import get_model_factory
from llm_chatbot_backend.chat.agents.agent_factory import get_agent_factory
from llm_chatbot_backend.chat.prompts.prompt_manager import get_prompt_manager
from llm_chatbot_backend.chat.context.context_manager import ContextManager
from llm_chatbot_backend.chat.context.token_counter import TokenCounter
from config.settings import get_settings

logger = logging.getLogger(__name__)


class ChatService:
    """Main chat service orchestrator."""

    def __init__(self):
        """Initialize chat service."""
        self.settings = get_settings()
        self.model_factory = get_model_factory()
        self.agent_factory = get_agent_factory()
        self.prompt_manager = get_prompt_manager()
        self.context_manager = ContextManager()
        self.token_counter = TokenCounter()
        self.session_store = SessionStore()
        self.message_store = MessageStore()

    async def send_message(
        self,
        db: AsyncSession,
        user: User,
        message: str,
        session_id: Optional[str] = None,
        custom_prompt_id: Optional[str] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Send a message and get a response.

        Args:
            db: Database session
            user: User instance
            message: User message
            session_id: Optional existing session ID
            custom_prompt_id: Optional custom prompt ID
            provider: Optional LLM provider override
            model: Optional model override
            temperature: Optional temperature override

        Returns:
            Dictionary with response, session info, and token usage
        """
        try:
            # Get or create session
            chat_session = await self._get_or_create_session(
                db=db,
                user=user,
                session_id=session_id,
                custom_prompt_id=custom_prompt_id
            )

            # Load conversation history
            messages = await self._load_conversation_history(db, chat_session)

            # Get provider and model
            provider = provider or self.settings.get_llm_provider()
            model = model or self.settings.get_llm_model()

            # Check if context compression is needed
            should_compress = self.context_manager.should_compress(
                messages=messages,
                provider=provider,
                model=model
            )

            if should_compress:
                messages, summary = await self._handle_context_compression(
                    db=db,
                    session=chat_session,
                    messages=messages
                )

            # Get system prompt
            system_prompt = await self._get_system_prompt(
                db=db,
                custom_prompt_id=custom_prompt_id,
                default_prompt=chat_session.system_prompt_text
            )

            # Create LLM
            llm = self.model_factory.create_llm(
                provider=provider,
                model=model,
                temperature=temperature
            )

            # Create agent
            agent = self.agent_factory.create_agent(
                llm=llm,
                system_prompt=system_prompt
            )

            # Prepare messages for agent
            langchain_messages = self._convert_to_langchain_messages(messages)
            langchain_messages.append(HumanMessage(content=message))

            # Invoke agent
            logger.info(f"Invoking agent for session {chat_session.id}")
            response = await agent.ainvoke({
                "messages": langchain_messages
            })

            # Extract AI response
            ai_message_content = self._extract_response_content(response)

            # Save user message
            await self._save_message(
                db=db,
                session_id=chat_session.id,
                role=MessageRole.USER,
                content=message,
                provider=provider,
                model=model
            )

            # Save AI message
            ai_message = await self._save_message(
                db=db,
                session_id=chat_session.id,
                role=MessageRole.ASSISTANT,
                content=ai_message_content,
                provider=provider,
                model=model
            )

            # Update session stats
            await self._update_session_stats(db, chat_session)

            # Get context stats
            context_stats = self.context_manager.get_context_stats(
                messages=messages + [ai_message],
                provider=provider,
                model=model
            )

            return {
                "session_id": chat_session.id,
                "message": ai_message_content,
                "message_id": ai_message.id,
                "token_usage": {
                    "input_tokens": ai_message.input_tokens or 0,
                    "output_tokens": ai_message.output_tokens or 0,
                    "total_tokens": ai_message.total_tokens or 0,
                    "estimated_cost": ai_message.cost or 0.0
                },
                "context_stats": context_stats,
                "provider": provider,
                "model": model
            }

        except Exception as e:
            logger.error(f"Error in send_message: {e}")
            raise

    async def _get_or_create_session(
        self,
        db: AsyncSession,
        user: User,
        session_id: Optional[str],
        custom_prompt_id: Optional[str]
    ) -> ChatSession:
        """Get existing session or create new one."""
        if session_id:
            # Try to get existing session
            session = await self.session_store.get_session(db, session_id, user.id)
            if session:
                return session
            logger.warning(f"Session {session_id} not found, creating new one")

        # Create new session
        system_prompt = self.prompt_manager.get_system_prompt("default")
        return await self.session_store.create_session(
            db=db,
            user_id=user.id,
            system_prompt_text=system_prompt,
            system_prompt_id=custom_prompt_id
        )

    async def _load_conversation_history(
        self,
        db: AsyncSession,
        session: ChatSession
    ) -> List[Message]:
        """Load conversation history from database."""
        messages = await self.message_store.get_messages_by_session(
            db=db,
            session_id=session.id,
            limit=100  # Load recent messages
        )
        return messages

    async def _handle_context_compression(
        self,
        db: AsyncSession,
        session: ChatSession,
        messages: List[Message]
    ) -> tuple[List[Message], str]:
        """Handle context compression."""
        logger.info(f"Context compression triggered for session {session.id}")

        compressed_messages, summary = self.context_manager.compress_context(messages)

        # Optionally save summary as a system message
        if summary:
            await self._save_message(
                db=db,
                session_id=session.id,
                role=MessageRole.SYSTEM,
                content=f"[Previous conversation summary]\n{summary}",
                provider="system",
                model="compression"
            )

        return compressed_messages, summary

    async def _get_system_prompt(
        self,
        db: AsyncSession,
        custom_prompt_id: Optional[str],
        default_prompt: Optional[str]
    ) -> str:
        """Get system prompt from custom prompt or default."""
        if custom_prompt_id:
            custom_prompt = await self.prompt_manager.get_custom_prompt(
                db=db,
                prompt_id=custom_prompt_id
            )
            if custom_prompt:
                # Increment usage count
                await self.prompt_manager.increment_usage(db, custom_prompt_id)
                return custom_prompt.content

        # Fallback to default
        return default_prompt or self.prompt_manager.get_system_prompt("default") or ""

    def _convert_to_langchain_messages(self, messages: List[Message]) -> List:
        """Convert database messages to LangChain message format."""
        langchain_messages = []

        for msg in messages:
            if msg.role == MessageRole.USER:
                langchain_messages.append(HumanMessage(content=msg.content))
            elif msg.role == MessageRole.ASSISTANT:
                langchain_messages.append(AIMessage(content=msg.content))
            elif msg.role == MessageRole.SYSTEM:
                langchain_messages.append(SystemMessage(content=msg.content))

        return langchain_messages

    def _extract_response_content(self, response: Dict[str, Any]) -> str:
        """Extract content from agent response."""
        # LangGraph response format
        if "messages" in response and response["messages"]:
            last_message = response["messages"][-1]
            if hasattr(last_message, "content"):
                return last_message.content
            return str(last_message)

        # Fallback
        return str(response)

    async def _save_message(
        self,
        db: AsyncSession,
        session_id: str,
        role: MessageRole,
        content: str,
        provider: str,
        model: str,
        tool_calls: Optional[List[Dict]] = None
    ) -> Message:
        """Save message to database with token tracking."""
        # Count tokens
        input_tokens = 0
        output_tokens = 0
        total_tokens = 0
        cost = 0.0

        if role == MessageRole.ASSISTANT:
            # Estimate tokens for output
            output_tokens = self.token_counter.count_tokens(content, model)
            total_tokens = output_tokens
            cost = self.token_counter.estimate_cost(0, output_tokens, provider, model)
        elif role == MessageRole.USER:
            # Estimate tokens for input
            input_tokens = self.token_counter.count_tokens(content, model)
            total_tokens = input_tokens
            cost = self.token_counter.estimate_cost(input_tokens, 0, provider, model)

        # Create message
        message = await self.message_store.create_message(
            db=db,
            session_id=session_id,
            role=role,
            content=content,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=cost,
            tool_calls=tool_calls
        )

        return message

    async def _update_session_stats(
        self,
        db: AsyncSession,
        session: ChatSession
    ) -> None:
        """Update session statistics."""
        # Get all messages for this session
        messages = await self.message_store.get_messages_by_session(
            db=db,
            session_id=session.id
        )

        # Calculate totals
        total_tokens = sum(msg.total_tokens or 0 for msg in messages)
        total_cost = sum(msg.cost or 0.0 for msg in messages)
        message_count = len(messages)

        # Update session
        await self.session_store.update_session_stats(
            db=db,
            session_id=session.id,
            total_tokens=total_tokens,
            total_cost=total_cost,
            message_count=message_count
        )

    async def get_session_history(
        self,
        db: AsyncSession,
        user: User,
        session_id: str
    ) -> Dict[str, Any]:
        """
        Get session with full message history.

        Args:
            db: Database session
            user: User instance
            session_id: Session ID

        Returns:
            Dictionary with session and messages
        """
        session = await self.session_store.get_session(db, session_id, user.id)

        if not session:
            raise ValueError(f"Session {session_id} not found")

        messages = await self.message_store.get_messages_by_session(
            db=db,
            session_id=session_id
        )

        return {
            "session": {
                "id": session.id,
                "status": session.status,
                "total_tokens": session.total_tokens,
                "total_cost": session.total_cost,
                "message_count": session.message_count,
                "created_at": session.created_at.isoformat() if session.created_at else None,
                "updated_at": session.updated_at.isoformat() if session.updated_at else None
            },
            "messages": [
                {
                    "id": msg.id,
                    "role": msg.role,
                    "content": msg.content,
                    "token_usage": {
                        "input_tokens": msg.input_tokens,
                        "output_tokens": msg.output_tokens,
                        "total_tokens": msg.total_tokens,
                        "cost": msg.cost
                    },
                    "created_at": msg.created_at.isoformat() if msg.created_at else None
                }
                for msg in messages
            ]
        }


# Singleton instance
_chat_service: Optional[ChatService] = None


def get_chat_service() -> ChatService:
    """Get or create chat service singleton."""
    global _chat_service
    if _chat_service is None:
        _chat_service = ChatService()
    return _chat_service
