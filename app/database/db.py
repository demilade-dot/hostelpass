
import sqlite3
from pathlib import Path
from flask import current_app, g


def get_db():
    if "db" not in g:
        database_path = Path(current_app.config["DATABASE"])
        database_path.parent.mkdir(parents=True, exist_ok=True)

        g.db = sqlite3.connect(
            database_path,
            timeout=10
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")

    return g.db


def close_db(error=None):
    db = g.pop("db", None)

    if db is not None:
        db.close()


def init_db():
    db = get_db()

    schema_path = Path(current_app.root_path) / "database" / "schema.sql"

    with open(schema_path, "r", encoding="utf-8") as file:
        db.executescript(file.read())

    db.commit()
