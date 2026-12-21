"""Database connection and ordered SQL migration support for Tatva."""
from pathlib import Path
import sqlite3

from flask import current_app, g


MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def get_db():
    """Return the request-scoped connection to Tatva's canonical database."""
    if "_tatva_db" not in g:
        connection = sqlite3.connect(current_app.config["DATABASE"], timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        g._tatva_db = connection
    return g._tatva_db


def close_db(exception=None):
    connection = g.pop("_tatva_db", None)
    if connection is not None:
        connection.close()


def init_app(app):
    """Create the database and apply migrations that have not run yet."""
    database_path = Path(app.config["DATABASE"])
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(str(database_path), timeout=10)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.commit()

        for migration_path in sorted(MIGRATIONS_DIR.glob("[0-9]*.sql")):
            version = migration_path.name
            applied = connection.execute(
                "SELECT 1 FROM schema_migrations WHERE version = ?",
                (version,),
            ).fetchone()
            if applied:
                continue

            sql = migration_path.read_text(encoding="utf-8")
            connection.executescript(sql)
            connection.execute(
                "INSERT INTO schema_migrations (version) VALUES (?)",
                (version,),
            )
            connection.commit()
    finally:
        connection.close()

    app.teardown_appcontext(close_db)
