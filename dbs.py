#!/usr/bin/env python3
"""
dbs.py
- Creates database if not exists
- Creates all tables
- Seeds users, admins, categories, books, library_config, issues
"""
from app.models import User,LibraryConfig,Category,Book,Issue
import os
import random
from datetime import datetime, timedelta
from decimal import Decimal

from dotenv import load_dotenv
from sqlalchemy import (
    create_engine,text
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
        role="admin",
        phone="7412589630",
        address=f"Sample Address {i}",

    )
    session.add(user)
    users.append(user)

# Members
for i in range(1, 26):
    user = User(
        name=f"User {i}",
        email=f"user{i}@library.com",
        password_hash=generate_password_hash("user123"),
        role="member",
        phone="7412589630",
        address=f"Sample Address {i}",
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
