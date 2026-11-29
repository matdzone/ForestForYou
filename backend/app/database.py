from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from . import config
from .db_migrations import ensure_user_columns
from .models import Base


def resolve_database_url() -> str:
    """Prefer the environment; app/db_config.py is only a local development fallback."""
    if config.DATABASE_URL:
        return config.DATABASE_URL

    try:
        from .db_config import DATABASE_URL as default_database_url
    except ModuleNotFoundError:
        default_database_url = None

    if not default_database_url:
        raise RuntimeError(
            "Database configuration is missing. Set DATABASE_URL in the environment "
            "or define it in app/db_config.py."
        )

    return default_database_url


engine = create_engine(resolve_database_url(), pool_size=10, max_overflow=20)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    ensure_user_columns(engine)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
