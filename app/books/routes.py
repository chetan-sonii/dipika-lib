# app/books/routes.py
from flask import Blueprint, render_template, request, jsonify, current_app, url_for
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from sqlalchemy import or_, func
from app.extensions import db
from app.models import Book, Category, Issue, LibraryConfig

books_bp = Blueprint("books", __name__, url_prefix="/books", template_folder="templates")


@books_bp.route("/", methods=["GET"])
def index():
    """
    Browse page — server-rendered list. Supports query params:
      - q: search string (title/author/isbn)
      - category: category id
      - sort: 'title'|'new'|'available'
      - page: int (1-based)
      - per_page: int
    """
    q = (request.args.get("q") or "").strip()
    category = request.args.get("category")
    sort = request.args.get("sort") or "title"
    page = max(1, int(request.args.get("page") or 1))
    per_page = int(request.args.get("per_page") or 12)

    query = Book.query

    if q:
        like = f"%{q}%"
        query = query.filter(or_(Book.title.ilike(like), Book.author.ilike(like), Book.isbn.ilike(like)))

    if category:
        try:
            cat_id = int(category)
            query = query.filter(Book.category_id == cat_id)
        except ValueError:
            pass

    # sorting
    if sort == "title":
        query = query.order_by(Book.title.asc())
    elif sort == "new":
        query = query.order_by(Book.id.desc())
    elif sort == "available":
        query = query.order_by(Book.available_copies.desc(), Book.title.asc())
    else:
        query = query.order_by(Book.title.asc())

    total = query.count()
    items = query.offset((page-1)*per_page).limit(per_page).all()

    # categories for filter
    categories = Category.query.order_by(Category.name.asc()).all()

    # build pagination data
    total_pages = (total + per_page - 1) // per_page

    return render_template(
        "users/browse_books.html",
        books=items,
        categories=categories,
        q=q,
        selected_category=category,
        sort=sort,
        page=page,
        per_page=per_page,
        total=total,
        total_pages=total_pages
    )


@books_bp.route("/<int:book_id>/json", methods=["GET"])
def book_json(book_id):
    """
    Returns JSON details for a book (used by modal).
    """
    book = Book.query.get_or_404(book_id)
    data = {
        "id": book.id,
        "title": book.title,
        "author": book.author,
        "isbn": book.isbn,
        "total_copies": book.total_copies,
        "available_copies": book.available_copies,
        "category": book.category.name if book.category else None,
        "thumbnail": book.thumbnail_url,
    }
    return jsonify(success=True, book=data)


@books_bp.route("/api/checkout/<int:book_id>", methods=["POST"])
@login_required
def api_checkout(book_id):
    """
    Checkout (issue) a book to current_user.
    Enforces:
      - book.available_copies > 0
      - current_user.active_issues_count() < max_books_per_user
      - user does not already have an active issue for the same book
    """
    book = Book.query.get_or_404(book_id)

    # check availability
    if book.available_copies <= 0:
        return jsonify(success=False, message="Book not available"), 400

    # check per-user limit
    cfg = LibraryConfig.get_rules()
    max_books = int(cfg["loan_rules"].get("max_books_per_user", 3))
    if current_user.active_issues_count() >= max_books:
        return jsonify(success=False, message=f"Loan limit reached (max {max_books} books)"), 400

    # check duplicate active issue
    existing = Issue.query.filter_by(user_id=current_user.id, book_id=book.id, returned_at=None).first()
    if existing:
        return jsonify(success=False, message="You already have this book issued."), 400

    # create issue
    now = datetime.utcnow()
    loan_days = int(cfg["loan_rules"].get("loan_days", 14))
    due_date = now + timedelta(days=loan_days)

    issue = Issue(
        user_id=current_user.id,
        book_id=book.id,
        issued_at=now,
        due_date=due_date,
        fine=0
    )

    book.available_copies = max(0, book.available_copies - 1)

    db.session.add(issue)
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify(success=False, message=f"DB error: {e}"), 500

    return jsonify(success=True, message="Book issued successfully", new_due=due_date.isoformat(), available_copies=book.available_copies)
