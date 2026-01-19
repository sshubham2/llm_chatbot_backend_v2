"""Database connection and session management."""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import StaticPool, NullPool
from config.settings import get_settings
from llm_chatbot_backend.core.models.db_models import Base
from contextlib import asynccontextmanager
from typing import AsyncGenerator
import logging

logger = logging.getLogger(__name__)


class Database:
    """Database connection manager with dual SQLite/PostgreSQL support."""

    def __init__(self) -> None:
        settings = get_settings()
        database_url = settings.database_url

        # Determine pool class based on database type
        is_sqlite = database_url.startswith("sqlite")

        # Engine configuration
        engine_kwargs = {
            "echo": settings.log_level == "DEBUG",
        }

        if is_sqlite:
            # SQLite-specific configuration
            engine_kwargs["poolclass"] = StaticPool
            engine_kwargs["connect_args"] = {"check_same_thread": False}
            logger.info("Using SQLite database")
        else:
            # PostgreSQL-specific configuration
            engine_kwargs["poolclass"] = NullPool  # Use NullPool or configure pool size
            logger.info("Using PostgreSQL database")

        # Create async engine
        self.engine = create_async_engine(database_url, **engine_kwargs)

        # Create session factory
        self.SessionLocal = async_sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False
        )

    async def create_tables(self) -> None:
        """Create all database tables."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables created")

    async def drop_tables(self) -> None:
        """Drop all database tables (for testing)."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        logger.info("Database tables dropped")

    @asynccontextmanager
    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get a database session."""
        async with self.SessionLocal() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def close(self) -> None:
        """Close database connection."""
        await self.engine.dispose()
        logger.info("Database connection closed")


# Singleton instance
_database: Database | None = None


def get_database() -> Database:
    """Get or create database singleton."""
    global _database
    if _database is None:
        _database = Database()
    return _database
