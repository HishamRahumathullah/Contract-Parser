from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool
from app.core.config import settings

# FastAPI API server (long-lived connections)
api_engine = create_async_engine(
    settings.DATABASE_URL,
    pool_size=5,
    max_overflow=10,
    pool_recycle=1800,
    pool_pre_ping=True,
    echo=False
)
API_SESSION = sessionmaker(api_engine, class_=AsyncSession, expire_on_commit=False)

# Celery/Background workers (short-lived, no pooling)
worker_engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
WORKER_SESSION = sessionmaker(worker_engine, class_=AsyncSession, expire_on_commit=False)
