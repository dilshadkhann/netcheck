import os
import sqlite3
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30), name="IST")

DB_PATH = "netproof.db"

def configure(path):
    global DB_PATH
    DB_PATH = path
    os.makedirs(os.path.dirname(path), exist_ok=True)

    with sqlite3.connect(DB_PATH) as db:
        # Do not alter or delete the v1.0 checks table.
        db.execute("""
            CREATE TABLE IF NOT EXISTS test_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                kind TEXT NOT NULL,
                success INTEGER NOT NULL,
                value REAL,
                details TEXT
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        db.commit()

def save_result(kind, success, value=None, details=""):
    with sqlite3.connect(DB_PATH) as db:
        db.execute(
            """INSERT INTO test_results
               (created_at,kind,success,value,details)
               VALUES(?,?,?,?,?)""",
            ( datetime.now(IST).isoformat(timespec="seconds"),
              kind, int(success), value, str(details)[:500])
        )
        db.commit()

def history(limit=100):
    rows = []
    with sqlite3.connect(DB_PATH) as db:
        tables = {
            r[0] for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }

        if "checks" in tables:
            columns = {
                r[1] for r in db.execute("PRAGMA table_info(checks)").fetchall()
            }
            if {"checked_at", "success", "latency_ms", "message"}.issubset(columns):
                old = db.execute(
                    """SELECT checked_at,success,latency_ms,message
                       FROM checks ORDER BY id DESC LIMIT ?""", (limit,)
                ).fetchall()
                rows.extend(
                    (at, "Connectivity (v1)", success, latency, message)
                    for at, success, latency, message in old
                )

        new = db.execute(
            """SELECT created_at,kind,success,value,details
               FROM test_results ORDER BY id DESC LIMIT ?""", (limit,)
        ).fetchall()
        rows.extend(new)

    rows.sort(key=lambda item: item[0], reverse=True)
    return rows[:limit]

def get_setting(key, default=""):
    with sqlite3.connect(DB_PATH) as db:
        row = db.execute(
            "SELECT value FROM settings WHERE key=?", (key,)
        ).fetchone()
        return row[0] if row else default

def set_setting(key, value):
    with sqlite3.connect(DB_PATH) as db:
        db.execute(
            "INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)",
            (key, str(value))
        )
        db.commit()


def clear_history():
    """Remove saved diagnostics while preserving settings and legacy schema."""
    with sqlite3.connect(DB_PATH) as db:
        db.execute("DELETE FROM test_results")
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "checks" in tables:
            db.execute("DELETE FROM checks")
        db.commit()
