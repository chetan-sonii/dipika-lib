# app/users/routes.py
from flask import (
    Blueprint, render_template, request, jsonify, url_for, current_app
)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import os

from app.extensions import db
from app.models import Issue, LibraryConfig
from app.utils.return_service import return_book

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp"}

users_bp = Blueprint(
    "users",
    __name__,
    url_prefix="/users",
    template_folder="templates"
)


def _save_avatar_file(file_storage, user_id):
    filename = secure_filename(file_storage.filename)
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXT:
        return None, "Unsupported image format"
    avatars_dir = os.path.join(current_app.static_folder, "images","uploads", "avatars")
    os.makedirs(avatars_dir, exist_ok=True)
    new_name = f"{user_id}{ext}"
    path = os.path.join(avatars_dir, new_name)
    file_storage.save(path)
    return new_name, None


@users_bp.route("/dashboard")
@login_required
def dashboard():
    """
    Single dashboard page — server-rendered.
    """
    now = datetime.utcnow()

    total_issues = Issue.query.filter_by(user_id=current_user.id).count()
    active_issues = Issue.query.filter_by(user_id=current_user.id).filter(Issue.returned_at.is_(None)).count()
    total_fine_val = db.session.query(db.func.coalesce(db.func.sum(Issue.fine), 0)).filter(Issue.user_id == current_user.id).scalar() or 0

    # upcoming returns: active issues ordered by due date
    upcoming = (Issue.query
                .filter_by(user_id=current_user.id)
                .filter(Issue.returned_at.is_(None))
                .order_by(Issue.due_date.asc())
                .all())

    # nearest due (first active with due_date >= now or earliest overdue)
    nearest = None
    if upcoming:
        # prefer overdue first, else earliest due_date
        overdue_first = [i for i in upcoming if i.due_date < now]
        nearest = overdue_first[0] if overdue_first else upcoming[0]

    # recent activity (latest 10 issues)
    recent = (Issue.query
              .filter_by(user_id=current_user.id)
              .order_by(Issue.issued_at.desc())
              .limit(10)
              .all())

    return render_template(
        "users/dashboard.html",
        now=now,
        total_issues=total_issues,
        active_issues=active_issues,
        total_fine="%.2f" % total_fine_val,
        upcoming=upcoming,
        nearest=nearest,
        recent=recent
    )


@users_bp.route("/api/update-profile", methods=["POST"])
@login_required
def api_update_profile():
    """
    Accepts multipart/form-data with optional file 'avatar' and fields name, phone, address.
    Saves avatar file (if provided) and updates current_user.avatar.
    """
    name = request.form.get("name")
    phone = request.form.get("phone")
    address = request.form.get("address")

    # handle avatar file if present
    avatar_file = request.files.get("avatar")
    if avatar_file and avatar_file.filename:
        new_name, err = _save_avatar_file(avatar_file, current_user.id)
        if err:
            return jsonify(success=False, message=err), 400
        current_user.avatar = new_name

    changed = False
    if name and name != current_user.name:
        current_user.name = name; changed = True
    if phone is not None and phone != current_user.phone:
        current_user.phone = phone; changed = True
    if address is not None and address != current_user.address:
        current_user.address = address; changed = True

    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify(success=False, message=f"DB error: {e}"), 500

    avatar_url = None
    if current_user.avatar:
        avatar_url = url_for("static", filename=f"images/uploads/avatars/{current_user.avatar}")
    return jsonify(success=True, message="Profile updated", avatar_url=avatar_url)


# -------------------------
# My Books page (full)
# -------------------------
@users_bp.route("/my-books")
@login_required
def my_books():
    now = datetime.utcnow()

    # Active loans (not returned)
    active_q = Issue.query.filter_by(user_id=current_user.id).filter(Issue.returned_at.is_(None))
    # Overdue are a subset of active
    overdue_q = active_q.filter(Issue.due_date < now).order_by(Issue.due_date.asc())
    active_q_sorted = active_q.order_by(Issue.due_date.asc())

    returned_q = Issue.query.filter_by(user_id=current_user.id).filter(Issue.returned_at.is_not(None)).order_by(Issue.returned_at.desc())

    active = active_q_sorted.all()
    overdue = overdue_q.all()
    returned = returned_q.limit(50).all()  # last 50 returns

    total_issues = Issue.query.filter_by(user_id=current_user.id).count()
    active_count = active_q.count()
    overdue_count = overdue_q.count()
    returned_count = Issue.query.filter_by(user_id=current_user.id).filter(Issue.returned_at.is_not(None)).count()

    total_fine_val = db.session.query(db.func.coalesce(db.func.sum(Issue.fine), 0)).filter(Issue.user_id == current_user.id).scalar() or 0

    return render_template(
        "users/my_books.html",
        now=now,
        active=active,
        overdue=overdue,
        returned=returned,
        counts={
            "total": total_issues,
            "active": active_count,
            "overdue": overdue_count,
            "returned": returned_count,
            "fine": "%.2f" % total_fine_val
        }
    )


# -------------------------
# API: return (improved JSON)
# -------------------------
@users_bp.route("/api/return/<int:issue_id>", methods=["POST"])
@login_required
def api_return(issue_id):
    issue = Issue.query.get_or_404(issue_id)
    if issue.user_id != current_user.id:
        return jsonify(success=False, message="Unauthorized"), 403

    success, message = return_book(db=db.session, issue=issue)
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify(success=False, message=f"DB error: {e}"), 500

    # Reload issue to get updated returned_at and fine
    issue = Issue.query.get(issue_id)
    returned_at = issue.returned_at.isoformat() if issue.returned_at else None
    fine = str(issue.fine or 0)

    return jsonify(success=True, message=message, returned_at=returned_at, fine=fine)


# -------------------------
# API: renew (already similar; keep new_due)
# -------------------------
@users_bp.route("/api/renew/<int:issue_id>", methods=["POST"])
@login_required
def api_renew(issue_id):
    issue = Issue.query.get_or_404(issue_id)
    if issue.user_id != current_user.id:
        return jsonify(success=False, message="Unauthorized"), 403

    cfg = LibraryConfig.get_rules()
    loan_days = int(cfg["loan_rules"].get("loan_days", 14))

    if issue.returned_at:
        return jsonify(success=False, message="Cannot renew a returned book"), 400

    issue.due_date = issue.due_date + timedelta(days=loan_days)
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify(success=False, message=f"DB error: {e}"), 500

    return jsonify(success=True, message="Book renewed", new_due=issue.due_date.isoformat())