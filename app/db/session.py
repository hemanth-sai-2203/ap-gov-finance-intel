import os
import logging
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.core.config import settings

logger = logging.getLogger(__name__)

DATABASE_URL = settings.DATABASE_URL
if not DATABASE_URL:
    if settings.ALLOW_SQLITE_FALLBACK:
        logger.warning("DATABASE_URL is not set. SQLite fallback is explicitly enabled.")
        DATABASE_URL = "sqlite:///./fallback.db"
    else:
        raise RuntimeError(
            "DATABASE_URL is not configured. Set DATABASE_URL or explicitly set "
            "ALLOW_SQLITE_FALLBACK=true for local development."
        )

# Ensure proper dialect prefix for SQLAlchemy (postgresql+psycopg2://)
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg2://", 1)
elif DATABASE_URL.startswith("postgresql://") and not DATABASE_URL.startswith("postgresql+"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg2://", 1)

try:
    if DATABASE_URL.startswith("sqlite"):
        engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
    else:
        engine = create_engine(
            DATABASE_URL,
            pool_pre_ping=True,
            pool_recycle=300,
            pool_timeout=30,
            pool_size=5,
            max_overflow=10
        )
except Exception as e:
    logger.error("Failed to initialize configured database engine: %s", type(e).__name__)
    if DATABASE_URL.startswith("sqlite"):
        engine = create_engine("sqlite:///./fallback.db", connect_args={"check_same_thread": False})
    else:
        raise RuntimeError("Could not initialize the configured PostgreSQL database.") from e

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """Dependency helper to yield a DB session and close it cleanly."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
