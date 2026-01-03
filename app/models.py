# app/models.py
from datetime import datetime, timedelta
from decimal import Decimal
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from sqlalchemy import Enum,text
from sqlalchemy.sql import func

from app.extensions import db, login_manager
import os
from flask import current_app, url_for


# --------------------------------------------------
# User model
# --------------------------------------------------

class User(db.Model, UserMixin):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(Enum("admin", "member"), default="member", nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    address = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, server_default=func.now())
    is_active = db.Column(db.Boolean, default=True)
    issues = db.relationship("Issue", back_populates="user", lazy="dynamic")
    avatar = db.Column(db.String(100))

    def is_admin(self):
        return self.role == "admin"

    def active_issues_count(self):
        # returns count of active (not returned) issues
        return self.issues.filter(Issue.returned_at.is_(None)).count()

    def __repr__(self):
        return f"<User {self.email} ({self.role})>"

    def avatar_default_url(self):
        return f"images/uploads/avatars"


@login_manager.user_loader
def load_user(user_id):
    user = User.query.get(int(user_id))
    return user



# --------------------------------------------------
# Category model
# --------------------------------------------------

class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)

    books = db.relationship("Book", back_populates="category", lazy="dynamic")

    def __repr__(self):
        return f"<Category {self.name}>"


# --------------------------------------------------
# Book model
# --------------------------------------------------

# ---------- Book model (updated) ----------
# --------------------------------------------------
# Book model
# --------------------------------------------------

class Book(db.Model):
    __tablename__ = "books"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    author = db.Column(db.String(120), nullable=False)
    isbn = db.Column(db.String(20), unique=True, nullable=False)

    total_copies = db.Column(db.Integer, nullable=False)
    available_copies = db.Column(db.Integer, nullable=False)

    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    category = db.relationship("Category", back_populates="books")

    issues = db.relationship("Issue", back_populates="book", lazy="dynamic")

    # 🔹 NEW FIELD: filename only
    cover = db.Column(
        db.String(150),
        nullable=False,
        default="book_placeholder.png"
    )

    def is_available(self):
        return self.available_copies > 0

    def __repr__(self):
        return f"<Book {self.title} ({self.available_copies}/{self.total_copies})>"

    # ----------------------------
    # Thumbnail / cover handling
    # ----------------------------
    @property
    def thumbnail_url(self):
        """
        Always returns a valid image URL.
        Uses:
        static/images/uploads/books/thumbs/<cover>
        """
        base_path = "images/uploads/books/thumbs"
        filename = self.cover or "book_placeholder.png"

        abs_path = os.path.join(
            current_app.static_folder,
            base_path,
            filename
        )

        # if file does not exist → fallback
        if not os.path.exists(abs_path):
            filename = "book_placeholder.png"

        return url_for(
            "static",
            filename=f"{base_path}/{filename}"
        )



# --------------------------------------------------
# Issue model (heart of the system)
# --------------------------------------------------

class Issue(db.Model):
    __tablename__ = "issues"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    book_id = db.Column(db.Integer, db.ForeignKey("books.id"), nullable=False)

    issued_at = db.Column(db.DateTime, nullable=False, default=func.now())
    due_date = db.Column(db.DateTime, nullable=False)
    returned_at = db.Column(db.DateTime, nullable=True)
    fine = db.Column(db.Numeric(10, 2), default=Decimal("0.00"))

    user = db.relationship("User", back_populates="issues")
    book = db.relationship("Book", back_populates="issues")

    def is_active(self):
        return self.returned_at is None

    def calculate_fine(self):
        """
        Calculates fine based on JSON config.
        Does NOT commit automatically.
        """
        # import LibraryConfig at runtime (class is defined below)
        config = LibraryConfig.get_rules()
        grace_days = config["loan_rules"]["grace_days"]
        fine_per_day = Decimal(str(config["loan_rules"]["fine_per_day"]))

        effective_return = self.returned_at or datetime.utcnow()
        late_days = (effective_return - self.due_date).days

        if late_days > grace_days:
            self.fine = Decimal(late_days - grace_days) * fine_per_day
        else:
            self.fine = Decimal("0.00")

        return self.fine

    def __repr__(self):
        return f"<Issue user={self.user_id} book={self.book_id}>"


# --------------------------------------------------
# Library configuration (JSON-based)
# --------------------------------------------------

class LibraryConfig(db.Model):
    """
    Stores global library rules as JSON.
    Expected to contain ONLY ONE ROW.
    """
    __tablename__ = "library_config"

    id = db.Column(db.Integer, primary_key=True)
    config = db.Column(db.JSON, nullable=False)
    updated_at = db.Column(db.DateTime, server_default=func.now(), onupdate=func.now())

    @staticmethod
    def get_rules():
        """
        Always returns a valid config dict.
        Safe fallback included.
        """
        row = LibraryConfig.query.first()
        if row:
            return row.config

        # fallback (should never happen)
        return {
            "loan_rules": {
                "max_books_per_user": 3,
                "loan_days": 14,
                "grace_days": 3,
                "fine_per_day": 5
            }
        }

    @staticmethod
    def loan_days():
        return LibraryConfig.get_rules()["loan_rules"]["loan_days"]

    @staticmethod
    def max_books_per_user():
        return LibraryConfig.get_rules()["loan_rules"]["max_books_per_user"]

    def __repr__(self):
        return "<LibraryConfig singleton>"
