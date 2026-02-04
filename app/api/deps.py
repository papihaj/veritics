from app.core.security import get_current_user  # noqa: F401 – re-exported for endpoint use
from app.db.schema import SessionLocal


def get_db():
    """Yield a database session and ensure it is closed after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
