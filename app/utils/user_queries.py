from sqlalchemy import func
from app.models import Issue


def get_user_dashboard_data(user):
    """
    Returns aggregated data for user dashboard.
    """
    active_issues = (
        user.issues
        .filter(Issue.returned_at.is_(None))
        .all()
    )

    total_fine = sum(
        issue.fine or 0 for issue in active_issues
    )

    nearest_due = min(
        (issue.due_date for issue in active_issues),
        default=None
    )

    return {
        "user": user,
        "active_issues_count": len(active_issues),
        "total_fine": total_fine,
        "nearest_due_date": nearest_due
    }


def get_user_issues(user):
    """
    Returns all issues (active + returned) for a user.
    """
    return (
        Issue.query
        .filter_by(user_id=user.id)
        .order_by(Issue.issued_at.desc())
        .all()
    )
