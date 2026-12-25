"""
db.py
Database layer. By default the demo data in ./data/*.csv is loaded into an
in-memory SQLite database when the app starts — free, nothing to set up,
works on Vercel. Set DATABASE_URL to use a real Postgres instead (for
example a free Neon or Supabase database; run load_csv_to_db.py once).
"""

import csv
import os
import sqlite3
import threading
from contextlib import contextmanager

from dotenv import load_dotenv

load_dotenv()

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

SCHEMA = [
    """CREATE TABLE customers (
        customer_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        city TEXT
    )""",
    """CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL REFERENCES customers (customer_id),
        order_date TEXT NOT NULL,
        status TEXT NOT NULL,
        courier TEXT,
        tracking_no TEXT,
        eta_date TEXT,
        total_inr INTEGER NOT NULL,
        ship_city TEXT
    )""",
    """CREATE TABLE order_items (
        order_id INTEGER NOT NULL REFERENCES orders (order_id),
        product TEXT NOT NULL,
        qty INTEGER NOT NULL,
        unit_price_inr INTEGER NOT NULL
    )""",
    """CREATE TABLE tracking_events (
        order_id INTEGER NOT NULL REFERENCES orders (order_id),
        event_time TEXT NOT NULL,
        location TEXT,
        event TEXT NOT NULL
    )""",
]

TABLES = {
    "customers": ["customer_id", "name", "email", "city"],
    "orders": ["order_id", "customer_id", "order_date", "status", "courier", "tracking_no", "eta_date", "total_inr", "ship_city"],
    "order_items": ["order_id", "product", "qty", "unit_price_inr"],
    "tracking_events": ["order_id", "event_time", "location", "event"],
}
INT_COLS = {"customer_id", "order_id", "total_inr", "qty", "unit_price_inr"}


def read_csv(table: str) -> list[tuple]:
    cols = TABLES[table]
    with open(os.path.join(DATA_DIR, f"{table}.csv"), newline="", encoding="utf-8") as f:
        rows = []
        for r in csv.DictReader(f):
            rows.append(tuple(
                (int(r[c]) if c in INT_COLS else (r[c] or None)) for c in cols
            ))
    return rows


def load_all(cur, placeholder: str = "?") -> dict:
    """Create tables and fill them from the CSVs. Returns row counts."""
    for t in reversed(list(TABLES)):
        cur.execute(f"DROP TABLE IF EXISTS {t}")
    for stmt in SCHEMA:
        cur.execute(stmt)
    counts = {}
    for t, cols in TABLES.items():
        rows = read_csv(t)
        marks = ", ".join([placeholder] * len(cols))
        cur.executemany(f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({marks})", rows)
        counts[t] = len(rows)
    return counts


# ---- SQLite (default) ----
_sqlite = None
_lock = threading.Lock()


def _sqlite_conn():
    global _sqlite
    with _lock:
        if _sqlite is None:
            conn = sqlite3.connect(":memory:", check_same_thread=False)
            conn.row_factory = sqlite3.Row
            load_all(conn.cursor())
            conn.commit()
            _sqlite = conn
    return _sqlite


def reset_demo_data():
    """Reload the CSVs (used by tests, and to undo demo cancellations)."""
    global _sqlite
    with _lock:
        _sqlite = None
    _sqlite_conn()


@contextmanager
def cursor():
    """Yields (cur, placeholder). Rows come back as dict-like objects."""
    if DATABASE_URL:
        import psycopg2  # only needed in Postgres mode
        import psycopg2.extras

        conn = psycopg2.connect(DATABASE_URL, connect_timeout=8, cursor_factory=psycopg2.extras.RealDictCursor)
        try:
            with conn.cursor() as cur:
                yield cur, "%s"
            conn.commit()
        finally:
            conn.close()
    else:
        conn = _sqlite_conn()
        with _lock:
            cur = conn.cursor()
            try:
                yield cur, "?"
                conn.commit()
            finally:
                cur.close()


def rows(cur) -> list[dict]:
    return [dict(r) for r in cur.fetchall()]


def one(cur) -> dict | None:
    r = cur.fetchone()
    return dict(r) if r else None
