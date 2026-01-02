from app import db
from app.models import User, Book, Issue
from sqlalchemy import func, case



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