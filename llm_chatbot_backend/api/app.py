"""FastAPI application with lifespan management."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from llm_chatbot_backend.chat.storage.database import get_database
from llm_chatbot_backend.mcp.connection_manager import get_mcp_manager
from llm_chatbot_backend.api.middleware.rate_limiter import get_limiter
from config.settings import get_settings

logger = logging.getLogger(__name__)

# Security scheme for Swagger UI
security = HTTPBearer()

# Rate limiter
limiter = get_limiter()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.

    Handles startup and shutdown tasks:
    - Startup: Initialize database tables and MCP connections
    - Shutdown: Close MCP connections and database
    """
    logger.info("Starting application...")

    # Startup: Initialize database
    try:
        db = get_database()
        await db.create_tables()
        logger.info("Database tables created/verified")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise

    # Startup: Initialize MCP connections
    try:
        mcp_manager = get_mcp_manager()
        await mcp_manager.initialize()
        logger.info("MCP connections initialized")
    except Exception as e:
        logger.error(f"Failed to initialize MCP connections: {e}")
        # Don't fail startup if MCP initialization fails
        # The application can still function without MCP tools

    logger.info("Application startup complete")

    yield

    # Shutdown: Close MCP connections
    try:
        mcp_manager = get_mcp_manager()
        await mcp_manager.shutdown()
        logger.info("MCP connections closed")
    except Exception as e:
        logger.error(f"Error during MCP shutdown: {e}")

    # Shutdown: Close database
    try:
        db = get_database()
        await db.close()
        logger.info("Database connections closed")
    except Exception as e:
        logger.error(f"Error during database shutdown: {e}")

    logger.info("Application shutdown complete")


# Create FastAPI app
settings = get_settings()
app = FastAPI(
    title="LLM Chatbot API",
    description="Production-ready chatbot backend with MCP support and rate limiting",
    version="1.0.0",
    lifespan=lifespan
)

# Add rate limiting state
app.state.limiter = limiter

# Register rate limit exceeded handler
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Add rate limiting middleware
app.add_middleware(SlowAPIMiddleware)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Import and include routers
from llm_chatbot_backend.api.routes import health, chat, sessions, prompts, mcp, auth, analytics
from llm_chatbot_backend.api.routes.admin import mcp_access, users, audit, groups

# Include routers
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(sessions.router)
app.include_router(prompts.router)
app.include_router(mcp.router)
app.include_router(analytics.router)

# Admin routers
app.include_router(mcp_access.router)
app.include_router(users.router)
app.include_router(audit.router)
app.include_router(groups.router)


# WebSocket endpoint
from llm_chatbot_backend.api.websocket.chat_ws import websocket_chat_endpoint

app.websocket("/ws/chat")(websocket_chat_endpoint)


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": "LLM Chatbot API",
        "version": "1.0.0",
        "status": "running"
    }
