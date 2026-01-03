# app/books/routes.py
from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from sqlalchemy import or_
from app.extensions import db
from app.models import Book, Category, Issue, LibraryConfig

books_bp = Blueprint(
    "books",
    __name__,
    url_prefix="/books",
    template_folder="templates"
)

# ---------------------------
# Browse page (server render)
# ---------------------------
@books_bp.route("/", methods=["GET"])
def index():
    q = (request.args.get("q") or "").strip()
    category = request.args.get("category")
    sort = request.args.get("sort") or "title"
    page = max(1, int(request.args.get("page") or 1))
    per_page = int(request.args.get("per_page") or 12)

    query = Book.query

    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Book.title.ilike(like),
                Book.author.ilike(like),
                Book.isbn.ilike(like)
            )
        )

    if category:
        try:
            query = query.filter(Book.category_id == int(category))
        except ValueError:
            pass

    if sort == "new":
        query = query.order_by(Book.id.desc())
    elif sort == "available":
        query = query.order_by(Book.available_copies.desc(), Book.title.asc())
    else:
        query = query.order_by(Book.title.asc())

    total = query.count()
    books = query.offset((page - 1) * per_page).limit(per_page).all()
    categories = Category.query.order_by(Category.name.asc()).all()
    total_pages = (total + per_page - 1) // per_page

    return render_template(
        "users/browse_books.html",
        books=books,
        categories=categories,
        q=q,
        selected_category=category,
        sort=sort,
        page=page,
        per_page=per_page,
        total=total,
        total_pages=total_pages
    )


# ---------------------------
# Book JSON (modal)
# ---------------------------
@books_bp.route("/<int:book_id>/json", methods=["GET"])
def book_json(book_id):
    book = Book.query.get_or_404(book_id)

    return jsonify(
        success=True,
        book={
            "id": book.id,
            "title": book.title,
            "author": book.author,
            "isbn": book.isbn,
            "available_copies": book.available_copies,
            "category": book.category.name if book.category else None,
            "thumbnail": book.thumbnail_url,
        }
    )


# ---------------------------
# Checkout API (AJAX ONLY)
# ---------------------------
@books_bp.route("/api/checkout/<int:book_id>", methods=["POST"])
@login_required
def api_checkout(book_id):
    book = Book.query.get_or_404(book_id)

    # 🔒 Prevent duplicate active issue (race-safe)
    existing = (
        Issue.query
        .filter(
            Issue.user_id == current_user.id,
            Issue.book_id == book.id,
            Issue.returned_at.is_(None)
        )
        .with_for_update()
        .first()
    )

    if existing:
        return jsonify(success=False, message="You already have this book issued."), 400

    if book.available_copies <= 0:
        return jsonify(success=False, message="Book not available."), 400

    cfg = LibraryConfig.get_rules()
    max_books = int(cfg["loan_rules"].get("max_books_per_user", 3))
    if current_user.active_issues_count() >= max_books:
        return jsonify(success=False, message="Loan limit reached."), 400

    now = datetime.utcnow()
    due_date = now + timedelta(days=int(cfg["loan_rules"].get("loan_days", 14)))

    issue = Issue(
        user_id=current_user.id,
        book_id=book.id,
        issued_at=now,
        due_date=due_date,
        fine=0
    )

    book.available_copies -= 1

    db.session.add(issue)
    db.session.commit()

    return jsonify(
        success=True,
        message="Book issued successfully",
        available_copies=book.available_copies,
        new_due=due_date.isoformat()
    )
