# app/users/routes.py
from flask import Blueprint, render_template,flash,redirect,url_for
from flask_login import login_required, current_user
from app.models import Issue
from app.extensions import db
from app.utils.return_service import return_book
from app.utils.user_queries import (
    get_user_dashboard_data,
    get_user_issues
)

users_bp = Blueprint(
    "users",
    __name__,
    template_folder="templates"
)


@users_bp.route("/dashboard")
@login_required
def dashboard():
    """
    User overview page.
    """
    data = get_user_dashboard_data(current_user)
    return render_template("users/dashboard.html", **data)


@users_bp.route("/my-books")
@login_required
def my_books():
    """
    List of books issued by the user.
    """
    issues = get_user_issues(current_user)
    return render_template("users/my_books.html", issues=issues)

@users_bp.route("/return/<int:issue_id>", methods=["POST"])
@login_required
def return_issue(issue_id):
    issue = Issue.query.get_or_404(issue_id)

    # Security check
    if issue.user_id != current_user.id:
        flash("Unauthorized action.", "danger")
        return redirect(url_for("users.my_books"))

    success, message = return_book(db=db.session, issue=issue)

    flash(message, "success" if success else "danger")
    return redirect(url_for("users.my_books"))
