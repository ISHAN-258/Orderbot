"""
db_functions.py
Plain Python functions that hit the SQLite DB. These are the "tools"
the LLM will call via function/tool calling. Each returns a dict —
easy to json.dumps() straight back to the model.
"""

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "orderbot.db")


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_order_status(order_id: int) -> dict:
    """Where is my order? / has it been delivered?"""
    conn = _connect()
    row = conn.execute(
        "SELECT order_id, status, eta_days FROM orders WHERE order_id = ?",
        (order_id,),
    ).fetchone()
    conn.close()
    if not row:
        return {"error": f"No order found with id {order_id}"}
    return {
        "order_id": row["order_id"],
        "status": row["status"],
        "eta_days": row["eta_days"],
    }


def get_order_items(order_id: int) -> dict:
    """What's in my order?"""
    conn = _connect()
    row = conn.execute(
        "SELECT order_id, product FROM orders WHERE order_id = ?",
        (order_id,),
    ).fetchone()
    conn.close()
    if not row:
        return {"error": f"No order found with id {order_id}"}
    return {"order_id": row["order_id"], "product": row["product"]}


def get_customer_orders(customer_name: str) -> dict:
    """What orders has customer X placed?"""
    conn = _connect()
    rows = conn.execute(
        """
        SELECT o.order_id, o.product, o.status, o.eta_days
        FROM orders o
        JOIN customers c ON o.customer_id = c.customer_id
        WHERE LOWER(c.name) LIKE LOWER(?)
        """,
        (f"%{customer_name}%",),
    ).fetchall()
    conn.close()
    if not rows:
        return {"error": f"No customer found matching '{customer_name}'"}
    return {
        "customer_name": customer_name,
        "orders": [
            {
                "order_id": r["order_id"],
                "product": r["product"],
                "status": r["status"],
                "eta_days": r["eta_days"],
            }
            for r in rows
        ],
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
