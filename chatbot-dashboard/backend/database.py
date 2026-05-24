"""
Database Connection & Session Management
Development Comment: Async PostgreSQL connection pool using asyncpg and SQLAlchemy.
Provides session factory for async operations. Includes engine initialization and migration support.
Security: No hardcoded credentials - uses environment variables via config.py
"""

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import NullPool, QueuePool
from config import settings
import logging

logger = logging.getLogger(__name__)

def get_engine_for_url(db_url: str):
    """Create async engine based on DB URL type (PostgreSQL vs SQLite)"""
    if "postgresql" in db_url:
        kwargs = {
            "echo": settings.debug,
            "pool_pre_ping": True,  # Verify connections before use
            "connect_args": {"server_settings": {"jit": "off"}}  # Performance optimization
        }
        if settings.debug:
            kwargs["poolclass"] = NullPool
        else:
            kwargs["pool_size"] = 10
            kwargs["max_overflow"] = 20
            
        return create_async_engine(
            db_url.replace("postgresql://", "postgresql+asyncpg://"),
            **kwargs
        )
    else:
        # SQLite async engine
        if not db_url.startswith("sqlite+aiosqlite://"):
            if db_url.startswith("sqlite://"):
                db_url = db_url.replace("sqlite://", "sqlite+aiosqlite://")
            else:
                db_url = "sqlite+aiosqlite:///./rag_chatbot.db"
        return create_async_engine(
            db_url,
            echo=settings.debug,
        )

# Initialize engine and session factory
db_url = settings.database_url
engine = get_engine_for_url(db_url)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False
)


async def get_db_session() -> AsyncSession:
    """
    Dependency injection for FastAPI endpoints.
    Returns a clean async session for each request.
    Automatically handles rollback on exceptions.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception as e:
            await session.rollback()
            logger.error(f"Database session error: {str(e)}")
            raise
        finally:
            await session.close()


async def init_db():
    """Initialize database schema with auto-fallback to SQLite if PostgreSQL fails"""
    global engine, AsyncSessionLocal
    from models import Base
    
    logger.info(f"Connecting to database: {engine.url.render_as_string(hide_password=True)}")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database schema initialized successfully")
    except Exception as e:
        if "postgresql" in settings.database_url:
            logger.warning(f"⚠️ PostgreSQL connection failed ({str(e)}). Falling back to local SQLite database...")
            fallback_url = "sqlite+aiosqlite:///./rag_chatbot.db"
            
            # Recreate engine and sessionmaker
            await engine.dispose()
            engine = get_engine_for_url(fallback_url)
            AsyncSessionLocal = async_sessionmaker(
                engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autoflush=False
            )
            
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            logger.info("Database schema initialized successfully on SQLite database: ./rag_chatbot.db")
        else:
            logger.error(f"Database initialization failed: {str(e)}")
            raise


async def close_db():
    """Close database connection pool"""
    global engine
    if engine:
        await engine.dispose()
        logger.info("Database connections closed")
