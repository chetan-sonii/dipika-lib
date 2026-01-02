# app/books/routes.py
from flask import Blueprint, render_template, abort,redirect, url_for, flash
from flask_login import login_required,current_user
from app.utils.issue_service import issue_book
from app.models import Book
from app.extensions import db


books_bp = Blueprint(
    "books",
    __name__,
    template_folder="templates"
)


@books_bp.route("/")
@login_required
def index():
    """
    Browse all books.
    """
    books = (
        Book.query
        .order_by(Book.title.asc())
        .all()
    )
    return render_template("books/index.html", books=books)


@books_bp.route("/<int:book_id>")
@login_required
def detail(book_id):
    """
    View single book details.
    """
    book = Book.query.get(book_id)
    if not book:
        abort(404)

    return render_template("books/detail.html", book=book)

@books_bp.route("/<int:book_id>/issue", methods=["POST"])
@login_required
def issue(book_id):
    book = Book.query.get_or_404(book_id)

    success, message = issue_book(
        db=db.session,
        user=current_user,
        book=book
    )

    if success:
        flash(message, "success")
    else:
        flash(message, "danger")

    return redirect(url_for("books.detail", book_id=book.id))
