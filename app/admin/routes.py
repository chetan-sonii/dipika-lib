from flask import Blueprint, render_template, redirect, url_for, flash, request,jsonify,current_app,abort
from flask_login import login_required
from datetime import datetime,timedelta
import os
from werkzeug.utils import secure_filename
from datetime import datetime,timedelta
from app.extensions import db
from app.utils.decorators import admin_required
from app.models import User, Book, Issue, LibraryConfig,Category
from app.utils.admin_stats import get_admin_dashboard_stats, get_all_users_with_stats, get_user_issues, \
    get_user_summary, get_all_books_with_stats, get_books_stats


admin_bp = Blueprint(
    "admin",
    __name__,
    url_prefix="/admin",
    template_folder="templates"
)

# ==================================================
# DASHBOARD (PAGE LOAD)
# ==================================================

@admin_bp.route("/dashboard")
@login_required
@admin_required
def dashboard():
    stats = get_admin_dashboard_stats()
    recent_issues = Issue.query.order_by(Issue.issued_at.desc()).limit(8).all()

    available_books = Book.query.filter(Book.available_copies > 0).all()
    active_members = User.query.filter_by(role="member", is_active=True).all()

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        recent_issues=recent_issues,
        books=available_books,
        members=active_members
    )

# ==================================================
# API — DASHBOARD DATA (AJAX)
# ==================================================

@admin_bp.route("/api/stats")
@login_required
@admin_required
def api_dashboard_stats():
    """
    Returns live dashboard stats for AJAX refresh
    """
    return jsonify(get_admin_dashboard_stats())


@admin_bp.route("/api/recent-issues")
@login_required
@admin_required
def api_recent_issues():
    """
    Returns recent issues as JSON for AJAX table refresh
    """
    issues = Issue.query.order_by(Issue.issued_at.desc()).limit(8).all()

    return jsonify([
        {
            "id": i.id,
            "user": i.user.name,
            "user_id": i.user.id,
            "book": i.book.title,
            "due": i.due_date.strftime("%b %d, %Y"),
            "fine": i.calculate_fine(),
            "returned": bool(i.returned_at)
        }
        for i in issues
    ])

# ==================================================
# ISSUE BOOK — NORMAL (FORM SUBMIT)
# ==================================================

@admin_bp.route("/issue-book", methods=["POST"])
@login_required
@admin_required
def issue_book():
    user_id = request.form.get("user_id")
    book_id = request.form.get("book_id")

    user = User.query.get_or_404(user_id)
    book = Book.query.get_or_404(book_id)

    if user.active_issues_count() >= LibraryConfig.max_books_per_user():
        flash(
            f"Limit reached! {user.name} already has {LibraryConfig.max_books_per_user()} active books.",
            "danger"
        )
        return redirect(url_for("admin.dashboard"))

    if book.available_copies <= 0:
        flash("Error: No copies of this book are currently available.", "danger")
        return redirect(url_for("admin.dashboard"))

    new_issue = Issue(
        user_id=user.id,
        book_id=book.id,
        due_date=datetime.utcnow() + timedelta(days=LibraryConfig.loan_days())
    )

    book.available_copies -= 1
    db.session.add(new_issue)
    db.session.commit()

    flash(f"Success! '{book.title}' issued to {user.name}.", "success")
    return redirect(url_for("admin.dashboard"))

# ==================================================
# ISSUE BOOK — API (AJAX)
# ==================================================

@admin_bp.route("/api/issue-book", methods=["POST"])
@login_required
@admin_required
def api_issue_book():
    data = request.get_json()

    user = User.query.get_or_404(data.get("user_id"))
    book = Book.query.get_or_404(data.get("book_id"))

    if user.active_issues_count() >= LibraryConfig.max_books_per_user():
        return jsonify({"error": "User has reached book limit"}), 400

    if book.available_copies <= 0:
        return jsonify({"error": "No copies available"}), 400

    issue = Issue(
        user_id=user.id,
        book_id=book.id,
        due_date=datetime.utcnow() + timedelta(days=LibraryConfig.loan_days())
    )

    book.available_copies -= 1
    db.session.add(issue)
    db.session.commit()

    return jsonify({"success": True})

# ==================================================
# RETURN BOOK — NORMAL (LINK)
# ==================================================

@admin_bp.route("/return-book/<int:issue_id>")
@login_required
@admin_required
def return_book(issue_id):
    issue = Issue.query.get_or_404(issue_id)

    if issue.returned_at:
        flash("This book was already returned.", "info")
        return redirect(url_for("admin.dashboard"))

    issue.returned_at = datetime.utcnow()
    issue.calculate_fine()
    issue.book.available_copies += 1
    db.session.commit()

    flash(f"Book returned! Fine calculated: ₹{issue.fine}", "success")
    return redirect(url_for("admin.dashboard"))

# ==================================================
# RETURN BOOK — API (AJAX)
# ==================================================

@admin_bp.route("/api/return-book/<int:issue_id>", methods=["POST"])
@login_required
@admin_required
def api_return_book(issue_id):
    issue = Issue.query.get_or_404(issue_id)

    if issue.returned_at:
        return jsonify({"error": "Already returned"}), 400

    issue.returned_at = datetime.utcnow()
    issue.calculate_fine()
    issue.book.available_copies += 1
    db.session.commit()

    return jsonify({"success": True})

# ==================================================
# SETTINGS
# ==================================================


# ==================================================
# USERS
# ==================================================

@admin_bp.route("/users")
@login_required
@admin_required
def users():
    users_list = get_all_users_with_stats()
    return render_template("admin/users.html", users=users_list)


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
        summary=summary
    )


@admin_bp.route("/api/users/<int:user_id>/toggle", methods=["POST"])
@login_required
@admin_required
def api_toggle_user(user_id):
    user = User.query.get_or_404(user_id)

    if user.role == "admin":
        return jsonify({
            "success": False,
            "message": "Admin accounts cannot be blocked."
        }), 400

    user.is_active = not user.is_active
    db.session.commit()

    return jsonify({
        "success": True,
        "user_id": user.id,
        "is_active": user.is_active,
        "status_text": "Active" if user.is_active else "Blocked",
        "action_text": "Block" if user.is_active else "Unblock"
    })

# ==================================================
# BOOKS
# ==================================================

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
UPLOAD_BASE = os.path.join("static", "images", "uploads", "books", "thumbs")  # relative to project root
PLACEHOLDER_FILENAME = "book_placeholder.png"

def remove_existing_covers(book_id):
    """Remove any existing cover files for book_id in the thumbs directory."""
    upload_abs = os.path.join(current_app.root_path, UPLOAD_BASE)
    for ext in ("jpg", "jpeg", "png", "webp"):
        path = os.path.join(upload_abs, f"{book_id}.{ext}")
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                current_app.logger.exception("Failed to remove %s", path)





def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


# ---------- page render ----------
@admin_bp.route("/books")
@login_required
@admin_required
def books():
    """
    Render the Books admin page.
    - Calls get_all_books_with_stats() (which returns tuples (Book, total_issues, active_issues))
    - Flattens into a list of Book objects with additional attributes attached.
    """
    rows = get_all_books_with_stats()  # CALL the function

    # Unpack rows into pure Book objects and attach stats
    books_list = []
    for row in rows:
        # get_all_books_with_stats returns tuples: (Book, total_issues, active_issues)
        # but to be defensive, handle both tuple and single Book cases
        if isinstance(row, tuple) or isinstance(row, list):
            # expected shape: (Book, total_issues, active_issues)
            b = row[0]
            total_issues = row[1] or 0
            active_issues = row[2] or 0
        elif hasattr(row, "Book"):
            b = row.Book
            total_issues = getattr(row, "total_issues", 0) or 0
            active_issues = getattr(row, "active_issues", 0) or 0
        else:
            b = row
            total_issues = 0
            active_issues = 0

        # attach transient attributes for template convenience
        setattr(b, "total_issues", int(total_issues))
        setattr(b, "active_issues", int(active_issues))
        books_list.append(b)

    stats = get_books_stats()
    categories = Category.query.order_by(Category.name).all()

    return render_template(
        "admin/books.html",
        books=books_list,           # <-- pass plural 'books'
        stats=stats,
        categories=categories
    )

# ---------- API helpers ----------
def book_to_dict(book):
    # Accepts Book model or Row with .Book
    if hasattr(book, "Book"):
        b = book.Book
    else:
        b = book
    return {
        "id": b.id,
        "title": b.title,
        "author": b.author,
        "isbn": b.isbn,
        "total_copies": b.total_copies,
        "available_copies": b.available_copies,
        "category": b.category.name if b.category else None,
        "category_id": b.category_id,
        "thumbnail_url": b.thumbnail_url
    }

# ---------- API: list books ----------
@admin_bp.route("/api/books")
@login_required
@admin_required
def api_books_list():
    # return all books as JSON (used by AJAX to re-render cards)
    books_list = Book.query.order_by(Book.title).all()
    return jsonify([book_to_dict(b) for b in books_list])

# ---------- API: get single book ----------
@admin_bp.route("/api/books/<int:book_id>")
@login_required
@admin_required
def api_book_get(book_id):
    b = Book.query.get_or_404(book_id)
    return jsonify(book_to_dict(b))

# ---------- API: create new book (form via modal) ----------
@admin_bp.route("/api/books", methods=["POST"])
@login_required
@admin_required
def api_book_create():
    title = request.form.get("title") or (request.json and request.json.get("title"))
    author = request.form.get("author") or (request.json and request.json.get("author"))
    isbn = request.form.get("isbn") or (request.json and request.json.get("isbn"))
    total_copies = int(request.form.get("total_copies") or (request.json and request.json.get("total_copies") or 0))
    available_copies = int(request.form.get("available_copies") or (request.json and request.json.get("available_copies") or 0))
    category_id = request.form.get("category_id") or (request.json and request.json.get("category_id"))

    if not title or not author:
        return jsonify({"success": False, "message": "Title and author required"}), 400

    book = Book(
        title=title,
        author=author,
        isbn=isbn or "",
        total_copies=total_copies,
        available_copies=available_copies,
        category_id=int(category_id) if category_id else None
    )
    db.session.add(book)
    db.session.flush()  # don't commit yet; we need book.id

    # handle thumbnail file if present (save into uploads/thumbs and set book.cover)
    if "thumbnail" in request.files:
        f = request.files["thumbnail"]
        if f and f.filename and allowed_file(f.filename):
            ext = secure_filename(f.filename).rsplit(".", 1)[1].lower()
            fname = f"{book.id}.{ext}"
            upload_abs = os.path.join(current_app.root_path, UPLOAD_BASE)
            os.makedirs(upload_abs, exist_ok=True)
            save_path = os.path.join(upload_abs, fname)
            f.save(save_path)
            book.cover = fname

    db.session.commit()
    return jsonify({"success": True, "book": book_to_dict(book)})


# ---------- API: update book ----------
@admin_bp.route("/api/books/<int:book_id>", methods=["POST", "PUT"])
@login_required
@admin_required
def api_book_update(book_id):
    b = Book.query.get_or_404(book_id)

    # Accept both form (multipart) or json
    data = request.form if request.form else (request.json or {})
    title = data.get("title")
    author = data.get("author")
    isbn = data.get("isbn")
    total_copies = data.get("total_copies")
    available_copies = data.get("available_copies")
    category_id = data.get("category_id")

    if title is not None: b.title = title
    if author is not None: b.author = author
    if isbn is not None: b.isbn = isbn
    if total_copies is not None:
        try:
            b.total_copies = int(total_copies)
        except (TypeError, ValueError):
            pass
    if available_copies is not None:
        try:
            b.available_copies = int(available_copies)
        except (TypeError, ValueError):
            pass
    if category_id is not None:
        try:
            b.category_id = int(category_id)
        except (TypeError, ValueError):
            pass

    # handle thumbnail upload — prefer POST multipart/form-data from frontend
    if "thumbnail" in request.files:
        f = request.files["thumbnail"]
        if f and f.filename and allowed_file(f.filename):
            ext = secure_filename(f.filename).rsplit(".", 1)[1].lower()
            fname = f"{b.id}.{ext}"

            # remove previous covers (any extension)
            remove_existing_covers(b.id)

            upload_abs = os.path.join(current_app.root_path, UPLOAD_BASE)
            os.makedirs(upload_abs, exist_ok=True)
            f.save(os.path.join(upload_abs, fname))

            # update db field
            b.cover = fname

    db.session.commit()
    return jsonify({"success": True, "book": book_to_dict(b)})



# ---------- API: delete book ----------
# noinspection PyBroadException
@admin_bp.route("/api/books/<int:book_id>", methods=["DELETE"])
@login_required
@admin_required
def api_book_delete(book_id):
    b = Book.query.get_or_404(book_id)

    issue_count = Issue.query.filter_by(book_id=book_id).count()
    if issue_count > 0:
        return jsonify({
            "success": False,
            "message": f"Cannot delete book — {issue_count} issue(s) are linked to this book. Please resolve them first."
        }), 400

    # remove files from UPLOAD_BASE
    upload_abs = os.path.join(current_app.root_path, UPLOAD_BASE)
    try:
        for ext in ("jpg", "jpeg", "png", "webp"):
            path = os.path.join(upload_abs, f"{b.id}.{ext}")
            if os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    current_app.logger.exception("Failed to remove thumbnail %s", path)
    except Exception:
        current_app.logger.exception("Error while removing thumbnails %s", book_id)

    try:
        db.session.delete(b)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Failed to delete book %s: %s", book_id, e)
        return jsonify({
            "success": False,
            "message": "Internal server error while deleting book."
        }), 500

    return jsonify({"success": True})




# --------------- Page (server-rendered) ----------------
@admin_bp.route("/issues")
@login_required
@admin_required
def issues():
    """
    Render the admin issues page. The page itself uses AJAX to fetch
    the live issue list from /admin/api/issues.
    """
    return render_template("admin/issues.html")


# --------------- API: list issues ----------------
@admin_bp.route("/api/issues")
@login_required
@admin_required
def api_issues_list():
    """
    Return JSON list of issues (most recent first).
    Each entry includes book & user info plus status flags.
    """
    issues = Issue.query.order_by(Issue.issued_at.desc()).all()
    out = []
    now = datetime.utcnow()
    for i in issues:
        # calculate_fine updates self.fine but does not commit in model
        fine = float(i.calculate_fine() or 0.0)
        returned = bool(i.returned_at)
        overdue = (not returned) and (i.due_date < now)
        out.append({
            "id": i.id,
            "book": {
                "id": i.book.id if i.book else None,
                "title": i.book.title if i.book else "—"
            },
            "user": {
                "id": i.user.id if i.user else None,
                "name": i.user.name if i.user else "—",
                "email": i.user.email if i.user else ""
            },
            "issued_at": i.issued_at.isoformat(),
            "due_date": i.due_date.isoformat(),
            "returned_at": i.returned_at.isoformat() if i.returned_at else None,
            "fine": fine,
            "returned": returned,
            "overdue": overdue
        })
    return jsonify(out)


# --------------- API: return an issue (mark returned) ----------------
@admin_bp.route("/api/issues/<int:issue_id>/return", methods=["POST"])
@login_required
@admin_required
def api_issue_return(issue_id):
    issue = Issue.query.get_or_404(issue_id)
    if issue.returned_at:
        return jsonify({"success": False, "message": "Already returned"}), 400

    # mark returned
    issue.returned_at = datetime.utcnow()
    issue.calculate_fine()            # sets fine
    if issue.book:
        issue.book.available_copies += 1
    db.session.commit()
    return jsonify({"success": True, "fine": float(issue.fine)})


# --------------- API: renew (extend due date by loan_days) --------------
@admin_bp.route("/api/issues/<int:issue_id>/renew", methods=["POST"])
@login_required
@admin_required
def api_issue_renew(issue_id):
    issue = Issue.query.get_or_404(issue_id)
    if issue.returned_at:
        return jsonify({"success": False, "message": "Cannot renew a returned issue."}), 400

    # extend due_date by loan_days
    days = LibraryConfig.loan_days()
    issue.due_date = issue.due_date + timedelta(days=days)
    db.session.commit()
    return jsonify({"success": True, "new_due_date": issue.due_date.isoformat()})


# --------------- API: delete an issue (only if returned) ----------------
@admin_bp.route("/api/issues/<int:issue_id>", methods=["DELETE"])
@login_required
@admin_required
def api_issue_delete(issue_id):
    issue = Issue.query.get_or_404(issue_id)
    # do not allow deleting active issues
    if not issue.returned_at:
        return jsonify({"success": False, "message": "Cannot delete active issue. Return it first."}), 400

    db.session.delete(issue)
    db.session.commit()
    return jsonify({"success": True})



















# ---- Server-rendered settings page (GET) and non-AJAX POST fallback ----
@admin_bp.route("/settings", methods=["GET", "POST"])
@login_required
@admin_required
def settings():
    """
    Render settings page. Also accepts a normal form POST for backward compat,
    but recommends using AJAX endpoint /admin/api/settings for updates.
    """
    if request.method == "POST":
        # fallback form POST (keeps compatibility)
        try:
            max_books = int(request.form.get("max_books", 3))
            loan_days = int(request.form.get("loan_days", 14))
            grace_days = int(request.form.get("grace_days", 3))
            fine_per_day = float(request.form.get("fine_per_day", 5.0))
        except (TypeError, ValueError):
            flash("Invalid input values", "danger")
            return redirect(url_for("admin.settings"))

        new_conf = {
            "loan_rules": {
                "max_books_per_user": max_books,
                "loan_days": loan_days,
                "grace_days": grace_days,
                "fine_per_day": fine_per_day
            }
        }

        row = LibraryConfig.query.first()
        if row:
            row.config = new_conf
        else:
            row = LibraryConfig(config=new_conf)
            db.session.add(row)
        db.session.commit()

        flash("Library rules updated.", "success")
        return redirect(url_for("admin.settings"))

    # GET: render page
    config = LibraryConfig.get_rules()
    return render_template("admin/settings.html", config=config)


# ---- API: read settings (JSON) ----
@admin_bp.route("/api/settings", methods=["GET"])
@login_required
@admin_required
def api_get_settings():
    return jsonify(LibraryConfig.get_rules())


# ---- API: update settings (JSON). Accepts JSON or form-data ----
@admin_bp.route("/api/settings", methods=["POST"])
@login_required
@admin_required
def api_update_settings():
    """
    Expects JSON body like:
    { "loan_rules": { "max_books_per_user": 3, "loan_days": 14, "grace_days": 3, "fine_per_day": 5 } }
    Or top-level keys: max_books, loan_days, grace_days, fine_per_day
    """
    data = request.get_json(silent=True) or request.form or {}
    # accept both nested and flat keys for flexibility
    lr = data.get("loan_rules") or {}
    try:
        max_books = int(lr.get("max_books_per_user", data.get("max_books", 3)))
        loan_days = int(lr.get("loan_days", data.get("loan_days", 14)))
        grace_days = int(lr.get("grace_days", data.get("grace_days", 3)))
        fine_per_day = float(lr.get("fine_per_day", data.get("fine_per_day", 5.0)))
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Invalid numeric values"}), 400

    # Basic validation
    if max_books < 0 or loan_days <= 0 or grace_days < 0 or fine_per_day < 0:
        return jsonify({"success": False, "message": "Values must be non-negative and loan_days > 0"}), 400

    new_conf = {
        "loan_rules": {
            "max_books_per_user": max_books,
            "loan_days": loan_days,
            "grace_days": grace_days,
            "fine_per_day": fine_per_day
        }
    }

    row = LibraryConfig.query.first()
    if row:
        row.config = new_conf
    else:
        row = LibraryConfig(config=new_conf)
        db.session.add(row)
    db.session.commit()

    return jsonify({"success": True, "config": new_conf})


# ---- API: reset config to safe defaults ----
@admin_bp.route("/api/settings/reset", methods=["POST"])
@login_required
@admin_required
def api_reset_settings():
    default = {
        "loan_rules": {
            "max_books_per_user": 3,
            "loan_days": 14,
            "grace_days": 3,
            "fine_per_day": 5
        }
    }
    row = LibraryConfig.query.first()
    if row:
        row.config = default
    else:
        row = LibraryConfig(config=default)
        db.session.add(row)
    db.session.commit()
    return jsonify({"success": True, "config": default})