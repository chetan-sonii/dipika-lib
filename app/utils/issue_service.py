# app/utils/issue_service.py

from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.models import Issue, Book


def issue_book(*, db: Session, user, book):
    """
    Issues a book to a user.

    Rules:
    - Book must be available
    - User must not already have this book issued
    """

    # 1️⃣ Check availability
    if book.available_copies <= 0:
        return False, "This book is currently unavailable."

    # 2️⃣ Prevent duplicate issue
    existing_issue = (
        db.query(Issue)
        .filter(
            Issue.user_id == user.id,
            Issue.book_id == book.id,
            Issue.returned_at.is_(None)
        )
        .first()
    )

    if existing_issue:
        return False, "You have already issued this book."

    # 3️⃣ Create issue
    issued_at = datetime.utcnow()
    due_date = issued_at + timedelta(days=14)  # default (admin-controlled later)

    issue = Issue(
        user_id=user.id,
        book_id=book.id,
        issued_at=issued_at,
        due_date=due_date
    )

    # 4️⃣ Update inventory
    book.available_copies -= 1

    db.add(issue)
    db.commit()

    return True, "Book issued successfully."
