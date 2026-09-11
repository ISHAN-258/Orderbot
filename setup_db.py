"""
setup_db.py
Creates orderbot.db (SQLite) with sample customers + orders data.
Run once: python setup_db.py
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "orderbot.db")


def create_and_seed():
    # Fresh start every run — fine for a prototype demo.
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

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
            customer_id INTEGER NOT NULL,
            product TEXT NOT NULL,
            status TEXT NOT NULL,
            eta_days INTEGER,
            FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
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

    cur.executemany("INSERT INTO customers VALUES (?, ?, ?)", customers)
    cur.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", orders)

    conn.commit()
    conn.close()
    print(f"DB created + seeded at {DB_PATH}")
    print(f"{len(customers)} customers, {len(orders)} orders inserted.")


if __name__ == "__main__":
    create_and_seed()
