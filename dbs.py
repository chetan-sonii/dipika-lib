#!/usr/bin/env python3
"""
dbs.py
- Creates database if not exists
- Creates all tables
- Seeds users, admins, categories, books, library_config, issues
"""

import os
import random
from datetime import datetime, timedelta
from decimal import Decimal

from dotenv import load_dotenv
from sqlalchemy import (
    create_engine, Column, Integer, String, DateTime,
    ForeignKey, Enum, DECIMAL, JSON, text
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from sqlalchemy.sql import func
from werkzeug.security import generate_password_hash

# --------------------------------------------------
# Load environment variables
# --------------------------------------------------
load_dotenv()

DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")

DATABASE_URL = (
    f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

ENGINE_ROOT = create_engine(
    f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}",
    future=True
)

# --------------------------------------------------
# Drop & recreate database
# --------------------------------------------------
print("⚠ Dropping existing database...")
with ENGINE_ROOT.connect() as conn:
    conn.execute(text(f"DROP DATABASE IF EXISTS {DB_NAME}"))
    conn.execute(text(f"CREATE DATABASE {DB_NAME}"))
    conn.commit()

print("✅ Fresh database created.")

engine = create_engine(DATABASE_URL, future=True)
Session = sessionmaker(bind=engine)
session = Session()
Base = declarative_base()

# --------------------------------------------------
# Models (ONLY for seeding)
# --------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    name = Column(String(100))
    email = Column(String(120), unique=True)
    password_hash = Column(String(255))
    role = Column(Enum("admin", "member"), default="member")
    created_at = Column(DateTime, default=func.now())

    issues = relationship("Issue", back_populates="user")


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True)

    books = relationship("Book", back_populates="category")


class Book(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True)
    title = Column(String(200))
    author = Column(String(120))
    isbn = Column(String(20), unique=True)
    total_copies = Column(Integer)
    available_copies = Column(Integer)

    category_id = Column(Integer, ForeignKey("categories.id"))
    category = relationship("Category", back_populates="books")

    issues = relationship("Issue", back_populates="book")


class Issue(Base):
    __tablename__ = "issues"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    book_id = Column(Integer, ForeignKey("books.id"))

    issued_at = Column(DateTime)
    due_date = Column(DateTime)
    returned_at = Column(DateTime, nullable=True)
    fine = Column(DECIMAL(10, 2), default=0)

    user = relationship("User", back_populates="issues")
    book = relationship("Book", back_populates="issues")


class LibraryConfig(Base):
    """
    Stores all library rules in JSON format.
    Expected to have ONLY ONE ROW.
    """
    __tablename__ = "library_config"

    id = Column(Integer, primary_key=True)
    config = Column(JSON, nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())


# --------------------------------------------------
# Create tables
# --------------------------------------------------
print("▶ Creating tables...")
Base.metadata.create_all(engine)

# --------------------------------------------------
# Seeding data
# --------------------------------------------------

print("▶ Seeding library configuration (JSON)...")
config = LibraryConfig(
    config={
        "loan_rules": {
            "max_books_per_user": 3,
            "loan_days": 14,
            "grace_days": 3,
            "fine_per_day": 5
        }
    }
)
session.add(config)

print("▶ Seeding categories...")
category_names = [
    "Science",
    "Technology",
    "Literature",
    "History",
    "Finance"
]

categories = []
for name in category_names:
    cat = Category(name=name)
    session.add(cat)
    categories.append(cat)

session.flush()

print("▶ Seeding users...")
users = []

# Admins
for i in range(1, 6):
    user = User(
        name=f"Admin {i}",
        email=f"admin{i}@library.com",
        password_hash=generate_password_hash("admin123"),
        role="admin"
    )
    session.add(user)
    users.append(user)

# Members
for i in range(1, 26):
    user = User(
        name=f"User {i}",
        email=f"user{i}@library.com",
        password_hash=generate_password_hash("user123"),
        role="member"
    )
    session.add(user)
    users.append(user)

session.flush()

print("▶ Seeding books...")
books = []

for i in range(1, 101):
    total = random.randint(2, 6)
    book = Book(
        title=f"Book Title {i}",
        author=f"Author {random.randint(1, 30)}",
        isbn=f"ISBN-{100000 + i}",
        total_copies=total,
        available_copies=total,
        category=random.choice(categories)
    )
    session.add(book)
    books.append(book)

session.flush()

print("▶ Seeding issues...")
for _ in range(60):
    user = random.choice(users)
    book = random.choice(books)

    if book.available_copies <= 0:
        continue

    issued_at = datetime.now() - timedelta(days=random.randint(1, 25))
    due_date = issued_at + timedelta(days=14)

    returned = random.choice([True, False])
    returned_at = None
    fine = Decimal("0.00")

    if returned:
        returned_at = issued_at + timedelta(days=random.randint(5, 20))
        late_days = (returned_at - due_date).days
        if late_days > 3:
            fine = Decimal(late_days - 3) * Decimal("5.00")
    else:
        book.available_copies -= 1

    issue = Issue(
        user=user,
        book=book,
        issued_at=issued_at,
        due_date=due_date,
        returned_at=returned_at,
        fine=fine
    )
    session.add(issue)

session.commit()

print("✅ Database setup & seeding completed successfully.")
