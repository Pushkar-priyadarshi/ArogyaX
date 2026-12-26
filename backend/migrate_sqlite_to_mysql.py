r"""One-shot data migration from legacy SQLite (arogyax_dev.db) to MySQL 8.

Usage (PowerShell):
    cd backend
    ..\.venv\Scripts\python.exe migrate_sqlite_to_mysql.py
"""

import sqlite3
import sys

from sqlalchemy import inspect, text

from app import create_app
from app.config import BACKEND_DIR
from app.extensions import db

TABLE_ORDER = [
    "categories",
    "users",
    "listings",
    "notifications",
    "audit_logs",
    "recipient_preferences",
    "search_history",
    "user_feedback",
    "ai_chat_messages",
    "demand_forecasts",
    "listing_images",
    "listing_embeddings",
    "equipment_requests",
    "wishlists",
    "conversations",
    "safety_reports",
    "ai_analysis",
    "messages",
    "fraud_flags",
]


def main():
    sqlite_path = BACKEND_DIR / "arogyax_dev.db"
    if not sqlite_path.is_file():
        print(f"SQLite file not found: {sqlite_path}")
        return 1

    app = create_app()
    if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite"):
        print("Target database is still SQLite. Configure MySQL in backend/.env first.", file=sys.stderr)
        return 1

    src = sqlite3.connect(str(sqlite_path))
    src.row_factory = sqlite3.Row
    sqlite_tables = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    with app.app_context():
        db.create_all()
        inspector = inspect(db.engine)
        mysql_tables = set(inspector.get_table_names())

        migrated = {}
        for table in TABLE_ORDER:
            if table not in sqlite_tables or table not in mysql_tables:
                continue
            rows = src.execute(f'SELECT * FROM "{table}"').fetchall()
            if not rows:
                migrated[table] = 0
                continue

            cols = list(rows[0].keys())
            existing_ids = {
                r[0] for r in db.session.execute(text(f"SELECT id FROM `{table}`")).all()
            }
            col_list = ", ".join(f"`{c}`" for c in cols)
            val_list = ", ".join(f":{c}" for c in cols)
            stmt = text(f"INSERT INTO `{table}` ({col_list}) VALUES ({val_list})")

            inserted = 0
            for row in rows:
                payload = dict(row)
                if payload.get("id") in existing_ids:
                    continue
                db.session.execute(stmt, payload)
                inserted += 1
            db.session.commit()
            migrated[table] = inserted

    src.close()
    print("SQLite -> MySQL migration complete:")
    for table, count in migrated.items():
        if count:
            print(f"  {table}: +{count} row(s)")
    if not any(migrated.values()):
        print("  All SQLite rows were already present in MySQL.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
