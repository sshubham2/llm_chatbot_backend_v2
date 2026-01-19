"""Health check endpoints."""
import logging
from datetime import datetime
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from llm_chatbot_backend.api.dependencies.auth_deps import get_db
from llm_chatbot_backend.mcp.connection_manager import get_mcp_manager
from config.settings import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/")
async def health_check():
    """
    Basic health check endpoint (public).

    Returns:
        Health status
    """
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/detailed")
async def detailed_health_check(db: AsyncSession = Depends(get_db)):
    """
    Detailed health check with component status (public).

    Returns:
        Detailed health information including database and MCP status
    """
    settings = get_settings()
    mcp_manager = get_mcp_manager()

    # Check database
    db_status = "healthy"
    try:
        # Simple query to verify database connection
        await db.execute(text("SELECT 1"))
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        db_status = f"unhealthy: {str(e)}"

    # Check MCP servers
    mcp_servers = mcp_manager.get_server_statuses()
    mcp_healthy = sum(1 for s in mcp_servers if s.connected)
    mcp_total = len(mcp_servers)

    return {
        "status": "healthy" if db_status == "healthy" else "degraded",
        "timestamp": datetime.utcnow().isoformat(),
        "components": {
            "database": {
                "status": db_status,
                "type": "sqlite" if "sqlite" in settings.database_url else "postgresql"
            },
            "mcp": {
                "status": "healthy" if mcp_healthy > 0 else "unavailable",
                "connected_servers": mcp_healthy,
                "total_servers": mcp_total,
                "servers": [
                    {
                        "id": s.server_id,
                        "name": s.name,
                        "connected": s.connected,
                        "tool_count": s.tool_count
                    }
                    for s in mcp_servers
                ]
            },
            "llm": {
                "provider": settings.get_llm_provider(),
                "model": settings.get_llm_model()
            }
        }
    }
