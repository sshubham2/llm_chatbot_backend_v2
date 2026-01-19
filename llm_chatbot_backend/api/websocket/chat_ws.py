"""WebSocket chat endpoint with streaming support."""
import logging
import json
from typing import Optional
from fastapi import WebSocket, WebSocketDisconnect, Query
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.api.auth.api_key_validator import validate_api_key
from llm_chatbot_backend.api.middleware.websocket_rate_limiter import get_ws_rate_limiter
from llm_chatbot_backend.chat.storage.database import get_database
from llm_chatbot_backend.chat.storage.session_store import SessionStore
from llm_chatbot_backend.chat.storage.message_store import MessageStore
from llm_chatbot_backend.chat.llm.model_factory import get_model_factory
from llm_chatbot_backend.chat.agents.agent_factory import get_agent_factory
from llm_chatbot_backend.chat.prompts.prompt_manager import get_prompt_manager
from llm_chatbot_backend.chat.streaming.stream_handler import get_stream_handler
from llm_chatbot_backend.core.enums.transport_types import MessageRole

logger = logging.getLogger(__name__)


async def websocket_chat_endpoint(
    websocket: WebSocket,
    api_key: str = Query(..., description="API key for authentication")
):
    """
    WebSocket endpoint for real-time chat with streaming responses.

    Authentication:
        API key must be provided as a query parameter.
        Connection will be closed if API key is invalid.

    Message format (client to server):
        {
            "message": "user message",
            "session_id": "optional session ID",
            "custom_prompt_id": "optional custom prompt ID",
            "provider": "optional provider override",
            "model": "optional model override",
            "temperature": optional temperature override
        }

    Message format (server to client):
        {
            "type": "token",
            "content": "streamed token"
        }
        or
        {
            "type": "complete",
            "session_id": "session ID",
            "message_id": "message ID",
            "token_usage": {...},
            "context_stats": {...}
        }
        or
        {
            "type": "error",
            "error": "error message"
        }

    Args:
        websocket: WebSocket connection
        api_key: API key from query parameter
    """
    # Get database session
    db_manager = get_database()

    async with db_manager.get_session() as db:
        # Validate API key
        try:
            user = await validate_api_key(db, api_key)
            if not user:
                await websocket.close(code=1008, reason="Invalid API key")
                return
        except Exception as e:
            logger.error(f"API key validation failed: {e}")
            await websocket.close(code=1008, reason="Authentication failed")
            return

        # Check rate limit before accepting connection
        ws_limiter = get_ws_rate_limiter()
        allowed, retry_after = ws_limiter.check_rate_limit(user.id)

        if not allowed:
            # Rate limit exceeded - reject connection
            await websocket.close(
                code=1008,
                reason=f"Rate limit exceeded. Retry after {retry_after} seconds."
            )
            logger.warning(
                f"WebSocket connection rejected for user {user.id}: rate limit exceeded"
            )
            return

        # Accept connection
        await websocket.accept()
        logger.info(f"WebSocket connection accepted for user {user.id}")

        try:
            # Initialize services
            model_factory = get_model_factory()
            agent_factory = get_agent_factory()
            prompt_manager = get_prompt_manager()
            stream_handler = get_stream_handler()
            session_store = SessionStore()
            message_store = MessageStore()

            # Connection loop
            while True:
                # Receive message
                try:
                    data = await websocket.receive_text()
                    request = json.loads(data)
                except WebSocketDisconnect:
                    logger.info(f"WebSocket disconnected for user {user.id}")
                    break
                except json.JSONDecodeError as e:
                    await websocket.send_json({
                        "type": "error",
                        "error": f"Invalid JSON: {str(e)}"
                    })
                    continue

                # Check rate limit for this message
                allowed, retry_after = ws_limiter.check_rate_limit(user.id)
                if not allowed:
                    await websocket.send_json({
                        "type": "error",
                        "error": f"Rate limit exceeded. Please wait {retry_after} seconds.",
                        "retry_after": retry_after
                    })
                    continue

                # Extract request parameters
                user_message = request.get("message")
                if not user_message:
                    await websocket.send_json({
                        "type": "error",
                        "error": "Message is required"
                    })
                    continue

                session_id = request.get("session_id")
                custom_prompt_id = request.get("custom_prompt_id")
                provider = request.get("provider")
                model = request.get("model")
                temperature = request.get("temperature")

                try:
                    # Get or create session
                    if session_id:
                        chat_session = await session_store.get_session(db, session_id, user.id)
                        if not chat_session:
                            chat_session = await session_store.create_session(
                                db=db,
                                user_id=user.id,
                                system_prompt_text=prompt_manager.get_system_prompt("default"),
                                system_prompt_id=custom_prompt_id
                            )
                    else:
                        chat_session = await session_store.create_session(
                            db=db,
                            user_id=user.id,
                            system_prompt_text=prompt_manager.get_system_prompt("default"),
                            system_prompt_id=custom_prompt_id
                        )

                    # Load conversation history
                    messages = await message_store.get_messages_by_session(
                        db=db,
                        session_id=chat_session.id,
                        limit=50
                    )

                    # Get system prompt
                    if custom_prompt_id:
                        custom_prompt = await prompt_manager.get_custom_prompt(db, custom_prompt_id)
                        system_prompt = custom_prompt.content if custom_prompt else chat_session.system_prompt_text
                    else:
                        system_prompt = chat_session.system_prompt_text

                    # Create LLM and agent
                    llm = model_factory.create_llm(
                        provider=provider,
                        model=model,
                        temperature=temperature
                    )

                    agent = agent_factory.create_agent(
                        llm=llm,
                        system_prompt=system_prompt
                    )

                    # Convert messages to LangChain format
                    from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
                    langchain_messages = []
                    for msg in messages:
                        if msg.role == MessageRole.USER:
                            langchain_messages.append(HumanMessage(content=msg.content))
                        elif msg.role == MessageRole.ASSISTANT:
                            langchain_messages.append(AIMessage(content=msg.content))
                        elif msg.role == MessageRole.SYSTEM:
                            langchain_messages.append(SystemMessage(content=msg.content))

                    # Stream response
                    full_response = ""
                    async for token in stream_handler.stream_agent_response(
                        agent=agent,
                        messages=langchain_messages,
                        user_message=user_message
                    ):
                        full_response += token
                        await websocket.send_json({
                            "type": "token",
                            "content": token
                        })

                    # Save user message
                    await message_store.create_message(
                        db=db,
                        session_id=chat_session.id,
                        role=MessageRole.USER,
                        content=user_message
                    )

                    # Save AI message
                    ai_message = await message_store.create_message(
                        db=db,
                        session_id=chat_session.id,
                        role=MessageRole.ASSISTANT,
                        content=full_response
                    )

                    # Update session stats
                    await session_store.update_session_stats(
                        db=db,
                        session_id=chat_session.id,
                        total_tokens=sum(m.total_tokens or 0 for m in messages),
                        total_cost=sum(m.cost or 0.0 for m in messages),
                        message_count=len(messages) + 2
                    )

                    # Send completion message
                    await websocket.send_json({
                        "type": "complete",
                        "session_id": chat_session.id,
                        "message_id": ai_message.id,
                        "token_usage": {
                            "input_tokens": ai_message.input_tokens or 0,
                            "output_tokens": ai_message.output_tokens or 0,
                            "total_tokens": ai_message.total_tokens or 0,
                            "estimated_cost": ai_message.cost or 0.0
                        }
                    })

                except Exception as e:
                    logger.error(f"Error processing WebSocket message: {e}")
                    await websocket.send_json({
                        "type": "error",
                        "error": str(e)
                    })

        except Exception as e:
            logger.error(f"WebSocket error for user {user.id}: {e}")
        finally:
            logger.info(f"WebSocket connection closed for user {user.id}")
