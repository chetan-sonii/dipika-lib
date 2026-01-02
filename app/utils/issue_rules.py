from datetime import datetime, timedelta
from app.models import Issue
from app.utils.config import get_loan_rules
from app.extensions import db


def can_user_issue(user):
    rules = get_loan_rules()
    max_books = rules.get("max_books_per_user", 0)

    if max_books == 0:
        return True

    return user.active_issues_count() < max_books


def issue_book(user, book):
    if not book.is_available():
        raise ValueError("Book is not available")

    if not can_user_issue(user):
        raise ValueError("User has reached issue limit")

    rules = get_loan_rules()
    loan_days = rules.get("loan_days", 14)

    issue = Issue(
        user=user,
        book=book,
        issued_at=datetime.utcnow(),
        due_date=datetime.utcnow() + timedelta(days=loan_days),
    )

    book.available_copies -= 1

    db.session.add(issue)
    db.session.commit()

    return issue


def return_book(issue):
    if issue.returned_at:
        raise ValueError("Book already returned")

    issue.returned_at = datetime.utcnow()
    issue.calculate_fine()
    issue.book.available_copies += 1

    db.session.commit()
    return issue
