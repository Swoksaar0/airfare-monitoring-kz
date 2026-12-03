from urllib.parse import urlparse
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import settings


def _build_engine(url: str, pooled_runtime: bool = True) -> Engine:
    if url.startswith("postgresql"):
        kwargs: dict = {"pool_pre_ping": True, "hide_parameters": True}
        if pooled_runtime:
            kwargs["pool_recycle"] = 300
        return create_engine(url, **kwargs)
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)


engine = _build_engine(settings.DATABASE_URL, pooled_runtime=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

_migration_engine: Engine | None = None


def get_migration_engine() -> Engine:
    """Return direct (non-pooler) Neon engine for DDL/migrations when configured."""
    global _migration_engine
    if _migration_engine is not None:
        return _migration_engine

    runtime_url = settings.DATABASE_URL
    direct_url = settings.DATABASE_URL_UNPOOLED
    if runtime_url.startswith("postgresql") and direct_url.startswith("postgresql"):
        parsed_runtime = urlparse(runtime_url)
        parsed_direct = urlparse(direct_url)
        if (
            parsed_runtime.username == parsed_direct.username
            and parsed_runtime.path == parsed_direct.path
        ):
            _migration_engine = _build_engine(direct_url, pooled_runtime=False)
            return _migration_engine

    return engine


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
