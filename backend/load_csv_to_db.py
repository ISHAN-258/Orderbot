"""
load_csv_to_db.py
Data pipeline: reads customers.csv + orders.csv from ./data/ and loads
them into Azure Database for PostgreSQL.

This replaces hardcoding sample rows in Python — the source of truth is
now the CSV files, so swapping in a real export from another system
later is just replacing the CSV, no code change needed.

Run:
    python load_csv_to_db.py
"""

import os
import csv
import psycopg2
from dotenv import load_dotenv

load_dotenv()

PG_HOST = os.getenv("PG_HOST")
PG_PORT = os.getenv("PG_PORT", "5432")
PG_DBNAME = os.getenv("PG_DBNAME", "postgres")
PG_USER = os.getenv("PG_USER")
PG_PASSWORD = os.getenv("PG_PASSWORD")

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
CUSTOMERS_CSV = os.path.join(DATA_DIR, "customers.csv")
ORDERS_CSV = os.path.join(DATA_DIR, "orders.csv")


def _connect():
    return psycopg2.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DBNAME,
        user=PG_USER,
        password=PG_PASSWORD,
        sslmode="require",
    )


def create_tables(cur):
    cur.execute("DROP TABLE IF EXISTS orders")
    cur.execute("DROP TABLE IF EXISTS customers")
    cur.execute(
        """
        CREATE TABLE customers (
            customer_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL REFERENCES customers (customer_id),
            product TEXT NOT NULL,
            status TEXT NOT NULL,
            eta_days INTEGER
        )
        """
    )


def load_customers(cur):
    with open(CUSTOMERS_CSV, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = [
            (int(r["customer_id"]), r["name"], r["email"]) for r in reader
        ]
    cur.executemany(
        "INSERT INTO customers (customer_id, name, email) VALUES (%s, %s, %s)",
        rows,
    )
    return len(rows)


def load_orders(cur):
    with open(ORDERS_CSV, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = []
        for r in reader:
            eta = int(r["eta_days"]) if r["eta_days"].strip() != "" else None
            rows.append(
                (
                    int(r["order_id"]),
                    int(r["customer_id"]),
                    r["product"],
                    r["status"],
                    eta,
                )
            )
    cur.executemany(
        """
        INSERT INTO orders (order_id, customer_id, product, status, eta_days)
        VALUES (%s, %s, %s, %s, %s)
        """,
        rows,
    )
    return len(rows)


def run_pipeline():
    conn = _connect()
    cur = conn.cursor()

    create_tables(cur)
    n_customers = load_customers(cur)
    n_orders = load_orders(cur)

    conn.commit()
    cur.close()
    conn.close()

    print(f"Pipeline complete: loaded {n_customers} customers, {n_orders} orders")
    print(f"Source: {CUSTOMERS_CSV}, {ORDERS_CSV}")
    print(f"Target: {PG_HOST}/{PG_DBNAME}")


if __name__ == "__main__":
    run_pipeline()
