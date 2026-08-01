from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from app.core.config import settings

engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    except Exception:
        # Without this, a failed commit (e.g. an IntegrityError, or a
        # column mismatch from a stale schema) leaves the session's
        # underlying transaction in Postgres's "aborted -- every further
        # statement on this connection raises InFailedSqlTransaction"
        # state. Rolling back here means the *real* error is what
        # surfaces (via app/main.py's exception handlers), not a
        # confusing secondary one from whatever ran next on the same
        # session.
        db.rollback()
        raise
    finally:
        db.close()
