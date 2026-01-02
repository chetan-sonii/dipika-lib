#!/usr/bin/env python3
"""
replace_books_with_openlibrary.py

- Back up current `books` table to `books_backup_{ts}`
- Create `books_new` with same schema
- For each row in backup, try to enrich title/author from OpenLibrary by ISBN
- Insert rows into books_new preserving `id`, total_copies, available_copies, category_id
- Dry-run by default. Use --commit to rename tables to apply changes.

Usage:
  python test.py        # dry-run
  python test.py --commit
"""
import os
import sys
import time
import json
import argparse
import uuid
from datetime import datetime

import requests
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# -----------------------
# Config
# -----------------------
load_dotenv()  # expects .env in project root

DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME")

if not (DB_USER and DB_PASSWORD and DB_HOST and DB_PORT and DB_NAME):
    print("Missing DB_* env vars. Ensure your .env is loaded.")
    sys.exit(1)

DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"

OPENLIB_API = "https://openlibrary.org/api/books"
CACHE_FILE = "ol_cache.json"
SLEEP_BETWEEN = 0.4  # seconds pause between API calls (tune as needed)

# -----------------------
# Helpers
# -----------------------
def load_cache():
    if os.path.exists(CACHE_FILE):
        try:
            return json.load(open(CACHE_FILE, "r", encoding="utf-8"))
        except Exception:
            return {}
    return {}

def save_cache(cache):
    try:
        json.dump(cache, open(CACHE_FILE, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    except Exception:
        pass

def normalize_isbn(isbn_raw):
    if not isbn_raw:
        return None
    s = "".join(ch for ch in str(isbn_raw) if ch.isdigit() or ch in ("X", "x"))
    if len(s) in (10, 13):
        return s.upper()
    return None

def fetch_openlibrary_by_isbn(isbn):
    """
    Returns a dict (title, authors) or None.
    Uses OpenLibrary /api/books.
    """
    params = {"bibkeys": f"ISBN:{isbn}", "format": "json", "jscmd": "data"}
    try:
        r = requests.get(OPENLIB_API, params=params, timeout=8)
        r.raise_for_status()
        payload = r.json()
        key = f"ISBN:{isbn}"
        item = payload.get(key)
        if not item:
            return None
        title = item.get("title")
        authors = [a.get("name") for a in item.get("authors", []) if a.get("name")]
        return {"title": title or None, "authors": authors or []}
    except Exception:
        return None

# -----------------------
# Main process
# -----------------------
def main(commit=False):
    ts = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    backup_table = f"books_backup_{ts}"
    new_table = "books_new"

    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    conn = engine.connect()

    cache = load_cache()

    try:
        # 1) Create backup table
        print(f"> Creating backup table `{backup_table}` (copy from books)...")
        conn.execute(text(f"DROP TABLE IF EXISTS `{backup_table}`"))
        conn.execute(text(f"CREATE TABLE `{backup_table}` LIKE `books`"))
        conn.execute(text(f"INSERT INTO `{backup_table}` SELECT * FROM `books`"))
        print("  backup created.")

        # 2) Read rows from backup
        rows = conn.execute(text(f"SELECT * FROM `{backup_table}` ORDER BY id")).fetchall()
        total = len(rows)
        print(f"> {total} rows found in `{backup_table}`")

        if total == 0:
            print("No rows to process. Exiting.")
            return

        # 3) Create new table schema (same as books)
        print(f"> Creating new table `{new_table}` (schema copied from books)...")
        conn.execute(text(f"DROP TABLE IF EXISTS `{new_table}`"))
        conn.execute(text(f"CREATE TABLE `{new_table}` LIKE `{backup_table}`"))
        print("  new table created.")

        # 4) Iterate and enrich
        inserted = 0
        failures = 0
        summary = {"enriched": 0, "fallback": 0}

        with engine.begin() as trans_conn:
            for i, row in enumerate(rows, 1):
                # row is SQLAlchemy Row; use _mapping for dict-like access
                row_d = dict(row._mapping)
                orig_id = row_d.get("id")
                orig_title = row_d.get("title")
                orig_author = row_d.get("author")
                orig_isbn = row_d.get("isbn") or ""
                total_copies = row_d.get("total_copies") or 1
                available_copies = row_d.get("available_copies") or total_copies
                category_id = row_d.get("category_id")

                normalized = normalize_isbn(orig_isbn)
                enrich = None
                if normalized:
                    if normalized in cache:
                        enrich = cache[normalized]
                    else:
                        enrich = fetch_openlibrary_by_isbn(normalized)
                        cache[normalized] = enrich or {"_missing": True}
                        save_cache(cache)
                        time.sleep(SLEEP_BETWEEN)

                # prefer enrichment if it has a title
                if enrich and enrich.get("title"):
                    use_title = enrich["title"]
                    use_author = ", ".join(enrich.get("authors") or []) or orig_author
                    summary["enriched"] += 1
                else:
                    use_title = orig_title
                    use_author = orig_author
                    summary["fallback"] += 1
                    if not enrich:
                        failures += 1

                insert_sql = text(
                    "INSERT INTO `{new}` (id, title, author, isbn, total_copies, available_copies, category_id) "
                    "VALUES (:id, :title, :author, :isbn, :total_copies, :available_copies, :category_id)"
                    .replace("{new}", new_table)
                )

                trans_conn.execute(
                    insert_sql,
                    {
                        "id": orig_id,
                        "title": use_title,
                        "author": use_author,
                        "isbn": orig_isbn,
                        "total_copies": total_copies,
                        "available_copies": available_copies,
                        "category_id": category_id,
                    }
                )

                inserted += 1
                if i % 50 == 0 or i == total:
                    print(f"  processed {i}/{total} rows...")

        print(f"> Inserted {inserted} rows into `{new_table}`")
        print(f"> Enriched: {summary['enriched']}, fallback: {summary['fallback']}, failures: {failures}")

        # Summary and final swap instructions
        print("\nSUMMARY:")
        print(f"  backup table: {backup_table}")
        print(f"  new table:    {new_table}")
        print("  Next steps:")
        if not commit:
            print("    DRY RUN (no swap). If output looks good, re-run with --commit to swap tables.")
            print("    Example to commit:")
            print(f"      python {os.path.basename(__file__)} --commit")
        else:
            # perform swap safely
            print("  Committing: swapping tables now...")

            # generate a truly unique old name using uuid4
            safe_old = f"books_old_{uuid.uuid4().hex}"

            # ensure no collision (drop if exists just in case)
            print(f"  Preparing rename: will rename `books` -> `{safe_old}`, `{new_table}` -> `books`")
            conn.execute(text(f"DROP TABLE IF EXISTS `{safe_old}`"))

            rename_sql = f"""
RENAME TABLE
  `books` TO `{safe_old}`,
  `{new_table}` TO `books`;
"""
            conn.execute(text(rename_sql))
            print(f"  Renamed original `books` → `{safe_old}`, and `{new_table}` → `books`.")
            print("  Commit done. Keep backups until you verify everything.")

    except SQLAlchemyError as e:
        print("Database error:", e)
        raise
    except Exception as exc:
        print("Unexpected error:", exc)
        raise
    finally:
        try:
            conn.close()
        except Exception:
            pass
        save_cache(cache)
        print("Done.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Replace books table with OpenLibrary-enriched data.")
    parser.add_argument("--commit", action="store_true", help="Perform rename/swap (destructive). By default script runs in dry-run mode.")
    args = parser.parse_args()
    main(commit=args.commit)
