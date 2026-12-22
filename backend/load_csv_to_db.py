"""
load_csv_to_db.py
Only needed if you use a real Postgres (DATABASE_URL set, e.g. a free Neon
or Supabase database). Loads ./data/*.csv into it. Without DATABASE_URL the
app loads the CSVs into SQLite by itself and you can skip this.

Run:
    python load_csv_to_db.py
"""

import psycopg2

from db import DATABASE_URL, load_all


def run_pipeline():
    if not DATABASE_URL:
        raise SystemExit("Set DATABASE_URL first (or skip this: the app uses SQLite by default).")
    conn = psycopg2.connect(DATABASE_URL)
    try:
        with conn.cursor() as cur:
            counts = load_all(cur, placeholder="%s")
        conn.commit()
    finally:
        conn.close()
    print("Loaded:", ", ".join(f"{n} {t}" for t, n in counts.items()))


if __name__ == "__main__":
    run_pipeline()
