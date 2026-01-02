from flask import Blueprint, render_template,redirect,url_for,flash
from flask_login import login_required
from app.extensions import db
from app.utils.decorators import admin_required
from app.utils.admin_user_queries import get_admin_dashboard_stats,get_user_summary
from app.models import User,Book
from app.utils.admin_book_queries import get_all_books_with_stats
from app.utils.admin_user_queries import (
    get_all_users_with_stats,
    get_user_issues
)

admin_bp = Blueprint(
    "admin",
    __name__,
    url_prefix="/admin",
    template_folder="templates"
)

@admin_bp.route("/dashboard")
@login_required
@admin_required
def dashboard():
    """
    Admin dashboard overview.
    """
    stats = get_admin_dashboard_stats()
    return render_template("admin/dashboard.html", stats=stats)

@admin_bp.route("/users")
@login_required
@admin_required
def users():
    users = get_all_users_with_stats()
    return render_template("admin/users.html", users=users)


@admin_bp.route("/users/<int:user_id>")
@login_required
@admin_required
def user_detail(user_id):
    user = User.query.get_or_404(user_id)
    issues = get_user_issues(user_id)
    summary = get_user_summary(user.id)
    return render_template(
        "admin/user_detail.html",
        user=user,
        issues=issues,
        summary = get_user_summary(user.id)
    )


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@login_required
@admin_required
def toggle_user(user_id):
    user = User.query.get_or_404(user_id)

    if user.role == "admin":
        flash("Admin accounts cannot be blocked.", "danger")
        return redirect(url_for("admin.users"))

    user.is_active = not user.is_active
    db.session.commit()

    flash(
        f"User {'blocked' if not user.is_active else 'unblocked'} successfully.",
        "success"
    )
    return redirect(url_for("admin.users"))

@admin_bp.route("/books")
@login_required
@admin_required
def books():
    books = get_all_books_with_stats()
    return render_template("admin/books.html", books=books)

@admin_bp.route("/books/create")
@login_required
@admin_required
def books_create():
    return render_template("admin/book_form.html")

@admin_bp.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
@admin_required
def book_edit(book_id):
    book = Book.query.get_or_404(book_id)
    return render_template("admin/book_edit.html", book=book)
