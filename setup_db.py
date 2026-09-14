"""
setup_db.py
Creates + seeds tables (customers, orders) on Azure Database for
PostgreSQL. Run once (safe to re-run — drops and recreates tables):
    python setup_db.py
"""

import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

PG_HOST = os.getenv("PG_HOST")
PG_PORT = os.getenv("PG_PORT", "5432")
PG_DBNAME = os.getenv("PG_DBNAME", "postgres")
PG_USER = os.getenv("PG_USER")
PG_PASSWORD = os.getenv("PG_PASSWORD")


def create_and_seed():
    conn = psycopg2.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DBNAME,
        user=PG_USER,
        password=PG_PASSWORD,
        sslmode="require",
    )
    cur = conn.cursor()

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

    customers = [
        (1, "Ishan Tripathi", "ishan@example.com"),
        (2, "Priya Sharma", "priya@example.com"),
        (3, "Rahul Verma", "rahul@example.com"),
        (4, "Ananya Gupta", "ananya@example.com"),
        (5, "Karan Mehta", "karan@example.com"),
    ]

    orders = [
        (1001, 1, "Wireless Mouse", "Shipped", 2),
        (1002, 1, "Mechanical Keyboard", "Delivered", 0),
        (1003, 2, "USB-C Hub", "Processing", 5),
        (1004, 2, "Laptop Stand", "Shipped", 3),
        (1005, 3, "Noise Cancelling Headphones", "Delivered", 0),
        (1006, 3, "Webcam 1080p", "Cancelled", None),
        (1007, 4, "Portable SSD 1TB", "Processing", 4),
        (1008, 4, "Monitor 24-inch", "Shipped", 1),
        (1009, 5, "Gaming Chair", "Delivered", 0),
        (1010, 5, "Desk Lamp", "Processing", 6),
    ]

    cur.executemany("INSERT INTO customers VALUES (%s, %s, %s)", customers)
    cur.executemany(
        "INSERT INTO orders VALUES (%s, %s, %s, %s, %s)", orders
    )

    conn.commit()
    cur.close()
    conn.close()
    print(f"Connected to {PG_HOST}/{PG_DBNAME}")
    print(f"{len(customers)} customers, {len(orders)} orders inserted.")


if __name__ == "__main__":
    create_and_seed()