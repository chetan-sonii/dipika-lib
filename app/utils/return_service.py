# app/utils/return_service.py

from datetime import datetime
from decimal import Decimal

from app.models import Issue


def return_book(*, db, issue):
    """
    Returns a book for a user.

    Rules:
    - Issue must be active
    - Fine calculated if overdue
    """

    if issue.returned_at is not None:
        return False, "This book has already been returned."

    now = datetime.utcnow()
    issue.returned_at = now

    # Default rules (admin-configurable later)
    grace_days = 3
    fine_per_day = Decimal("5.00")

    overdue_days = (now.date() - issue.due_date.date()).days

    if overdue_days > grace_days:
        issue.fine = Decimal(overdue_days - grace_days) * fine_per_day
    else:
        issue.fine = Decimal("0.00")

    # Increase availability
    issue.book.available_copies += 1

    db.commit()

    return True, "Book returned successfully."
