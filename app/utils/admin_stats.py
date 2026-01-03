# app/utils/stats.py
from datetime import datetime
from sqlalchemy import func, case

from app import db
from app.models import User, Book, Issue, db


def get_admin_stats():
    """Calculates all dashboard metrics in one pass."""
    total_users = User.query.filter_by(role="member").count()
    total_books = Book.query.count()

    # Active Issues (not yet returned)
    active_issues_query = Issue.query.filter(Issue.returned_at.is_(None))
    active_count = active_issues_query.count()

    # Overdue Issues
    overdue_count = active_issues_query.filter(Issue.due_date < datetime.utcnow()).count()

    # Total Fines (Sum of all fines calculated in DB)
    total_fine = db.session.query(func.sum(Issue.fine)).scalar() or 0.00

    return {
        "total_users": total_users,
        "total_books": total_books,
        "active_issues": active_count,
        "overdue_issues": overdue_count,
        "total_fine": float(total_fine)
    }

def get_admin_dashboard_stats():
    """
    Returns aggregated stats for admin dashboard.
    """
    total_users = db.session.query(func.count(User.id)).scalar()
    total_books = db.session.query(func.count(Book.id)).scalar()

    active_issues = db.session.query(func.count(Issue.id))\
        .filter(Issue.returned_at.is_(None))\
        .scalar()

    overdue_issues = db.session.query(func.count(Issue.id))\
        .filter(
            Issue.returned_at.is_(None),
            Issue.due_date < func.now()
        )\
        .scalar()

    total_fine = db.session.query(
        func.coalesce(func.sum(Issue.fine), 0)
    ).scalar()

    return {
        "total_users": total_users,
        "total_books": total_books,
        "active_issues": active_issues,
        "overdue_issues": overdue_issues,
        "total_fine": float(total_fine),
    }

def get_all_users_with_stats():
    users = (
        db.session.query(
            User,
            func.count(Issue.id).label("total_issues"),
            func.sum(
                case(
                    (Issue.returned_at.is_(None), 1),
                    else_=0
                )
            ).label("active_issues")
        )
        .outerjoin(Issue, Issue.user_id == User.id)
        .group_by(User.id)
        .order_by(User.created_at.desc())
        .all()
    )

    return users

def get_user_issues(user_id):
    """
    Returns all issues for a specific user.
    """
    return (
        Issue.query
        .filter_by(user_id=user_id)
        .order_by(Issue.issued_at.desc())
        .all()
    )

def get_user_summary(user_id):
    total = Issue.query.filter_by(user_id=user_id).count()
    active = Issue.query.filter_by(user_id=user_id, returned_at=None).count()
    overdue = Issue.query.filter(
        Issue.user_id == user_id,
        Issue.returned_at.is_(None),
        Issue.due_date < func.now()
    ).count()
    total_fine = Issue.query.filter_by(user_id=user_id).with_entities(
        func.coalesce(func.sum(Issue.fine), 0)
    ).scalar()

    return {
        "total": total,
        "active": active,
        "overdue": overdue,
        "fine": total_fine or 0
    }


def get_all_books_with_stats():
    return (
        Book.query
        .outerjoin(Issue, Issue.book_id == Book.id)
        .add_columns(
            func.count(Issue.id).label("total_issues"),
            func.sum(
                case(
                    (Issue.returned_at.is_(None), 1),
                    else_=0
                )
            ).label("active_issues")
        )
        .group_by(Book.id)
        .order_by(Book.title.asc())
        .all()
    )


def get_books_stats():
    total_books = Book.query.count()

    available_copies = db.session.query(
        db.func.coalesce(db.func.sum(Book.available_copies), 0)
    ).scalar() or 0

    total_copies = db.session.query(
        db.func.coalesce(db.func.sum(Book.total_copies), 0)
    ).scalar() or 0

    issued_copies = total_copies - available_copies

    return {
        "total_books": total_books,
        "available_copies": int(available_copies),
        "issued_copies": int(issued_copies)
    }
