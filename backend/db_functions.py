"""
db_functions.py
Plain Python functions that hit the Postgres DB (Azure Database for
PostgreSQL). These are the "tools" the LLM will call via function/tool
calling. Each returns a dict — easy to json.dumps() straight back to
the model.
"""

import os
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

load_dotenv()

PG_HOST = os.getenv("PG_HOST")
PG_PORT = os.getenv("PG_PORT", "5432")
PG_DBNAME = os.getenv("PG_DBNAME", "postgres")
PG_USER = os.getenv("PG_USER")
PG_PASSWORD = os.getenv("PG_PASSWORD")


def _connect():
    conn = psycopg2.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DBNAME,
        user=PG_USER,
        password=PG_PASSWORD,
        sslmode="require",  # Azure Postgres requires SSL
        cursor_factory=psycopg2.extras.RealDictCursor,
    )
    return conn


def get_order_status(order_id: int) -> dict:
    """Where is my order? / has it been delivered?"""
    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        "SELECT order_id, status, eta_days FROM orders WHERE order_id = %s",
        (order_id,),
    )
    row = cur.fetchone()
    cur.close()
    conn.close()
    if not row:
        return {"error": f"No order found with id {order_id}"}
    return dict(row)


def get_order_items(order_id: int) -> dict:
    """What's in my order?"""
    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        "SELECT order_id, product FROM orders WHERE order_id = %s",
        (order_id,),
    )
    row = cur.fetchone()
    cur.close()
    conn.close()
    if not row:
        return {"error": f"No order found with id {order_id}"}
    return dict(row)


def get_customer_orders(customer_name: str) -> dict:
    """What orders has customer X placed?"""
    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT o.order_id, o.product, o.status, o.eta_days
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE LOWER(c.name) LIKE LOWER(%s)
        """,
        (f"%{customer_name}%",),
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    if not rows:
        return {"error": f"No customer found matching '{customer_name}'"}
    return {
        "customer_name": customer_name,
        "orders": [dict(r) for r in rows],
    }


# ---- Tool schema (OpenAI / Azure OpenAI function-calling format) ----
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "Get the shipping status and ETA for a single order by its order ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "integer",
                        "description": "The numeric order ID, e.g. 1001",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_order_items",
            "description": "Get the product(s) contained in a single order by its order ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "integer",
                        "description": "The numeric order ID, e.g. 1001",
                    }
                },
                "required": ["order_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_customer_orders",
            "description": "Get all orders placed by a customer, searched by (partial) name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_name": {
                        "type": "string",
                        "description": "Full or partial customer name, e.g. 'Priya'",
                    }
                },
                "required": ["customer_name"],
            },
        },
    },
]

# Map tool name -> actual python function, used to dispatch calls
FUNCTION_MAP = {
    "get_order_status": get_order_status,
    "get_order_items": get_order_items,
    "get_customer_orders": get_customer_orders,
}
