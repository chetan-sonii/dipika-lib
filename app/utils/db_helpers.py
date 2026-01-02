from app.extensions import db


def safe_commit():
    """
    Commit with automatic rollback on failure.
    """
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
