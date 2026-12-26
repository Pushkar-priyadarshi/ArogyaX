"""Initialize MySQL 8 database, apply migrations, and seed demo data.

Usage (PowerShell):
    cd backend
    python init_mysql.py            # create database if missing, apply schema, seed demo data
    python init_mysql.py --reset    # drop and recreate tables, then re-seed
"""

import os
import sys

import pymysql
from flask_migrate import stamp, upgrade

from app import create_app
from app.config import BACKEND_DIR, build_mysql_uri
from app.extensions import db
from seed import seed


def ensure_mysql_database():
    host = os.environ.get("MYSQL_HOST", "127.0.0.1")
    port = int(os.environ.get("MYSQL_PORT") or 3306)
    user = os.environ.get("MYSQL_USER", "arogyax_app")
    password = os.environ.get("MYSQL_PASSWORD", "")
    database = os.environ.get("MYSQL_DATABASE", "arogyax")

    # Validate database identifier to prevent SQL injection.
    if not database or not all(ch.isalnum() or ch == "_" for ch in database):
        raise ValueError(f"Invalid MYSQL_DATABASE name: {database!r}")

    conn = pymysql.connect(host=host, port=port, user=user, password=password, charset="utf8mb4")
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{database}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        conn.commit()
    finally:
        conn.close()
    print(f"MySQL database `{database}` ready on {host}:{port}.")


def main():
    reset = "--reset" in sys.argv
    try:
        ensure_mysql_database()
    except Exception as exc:
        print(f"Could not connect to MySQL: {exc}", file=sys.stderr)
        print(
            "Check that MySQL 8 Server is installed and running, and verify "
            "MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE in backend/.env.",
            file=sys.stderr,
        )
        return 1

    app = create_app()
    uri = build_mysql_uri().render_as_string(hide_password=True)
    print(f"Using database URI: {uri}")

    with app.app_context():
        if reset:
            db.drop_all()
        migrations_dir = BACKEND_DIR / "migrations"
        if migrations_dir.is_dir() and not reset:
            upgrade(directory=str(migrations_dir))
        else:
            db.create_all()
            if migrations_dir.is_dir():
                stamp(directory=str(migrations_dir))

    seed(app)
    return 0


if __name__ == "__main__":
    sys.exit(main())
