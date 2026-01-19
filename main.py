"""Main entry point for the LLM Chatbot API."""
import logging
import sys
from pathlib import Path

# Add project root to Python path
sys.path.insert(0, str(Path(__file__).parent))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('app.log')
    ]
)

logger = logging.getLogger(__name__)


if __name__ == "__main__":
    import uvicorn
    from config.settings import get_settings

    settings = get_settings()

    logger.info("Starting LLM Chatbot API...")
    logger.info(f"LLM Provider: {settings.get_llm_provider()}")
    logger.info(f"LLM Model: {settings.get_llm_model()}")
    logger.info(f"Database: {settings.database_url}")

    # Run server
    uvicorn.run(
        "llm_chatbot_backend.api.app:app",
        host="0.0.0.0",
        port=8000,
        reload=False,  # Set to True for development
        log_level="info"
    )
