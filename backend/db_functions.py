"""
db_functions.py
The "tools" the LLM can call. The model never writes SQL: it only picks one
of these functions and fills in the arguments; the backend runs fixed,
parameterised queries and hands the result back as a dict.

Privacy rule for the demo: anything that lists a customer's orders or
changes an order needs the customer's email, not just a name.
"""

from db import cursor, rows, one

MAX_ROWS = 20
CANCELLABLE = {"Processing", "Packed"}


def _norm_email(email: str) -> str:
    return (email or "").strip().lower()


def _order(cur, ph, order_id: int) -> dict | None:
    cur.execute(
        f"""SELECT order_id, order_date, status, courier, tracking_no, eta_date,
                   total_inr, ship_city
            FROM orders WHERE order_id = {ph}""",
        (int(order_id),),
    )
    return one(cur)


def get_order_status(order_id: int) -> dict:
    """Where is my order? Has it been delivered? When will it arrive?"""
    with cursor() as (cur, ph):
        o = _order(cur, ph, order_id)
        if not o:
            return {"error": f"No order found with id {order_id}"}
        cur.execute(
            f"""SELECT event_time, location, event FROM tracking_events
                WHERE order_id = {ph} ORDER BY event_time DESC LIMIT 1""",
            (int(order_id),),
        )
        o["latest_update"] = one(cur)
    return o


def get_order_items(order_id: int) -> dict:
    """What's in my order? How much did it cost?"""
    with cursor() as (cur, ph):
        o = _order(cur, ph, order_id)
        if not o:
            return {"error": f"No order found with id {order_id}"}
        cur.execute(
            f"SELECT product, qty, unit_price_inr FROM order_items WHERE order_id = {ph}",
            (int(order_id),),
        )
        items = rows(cur)
    return {"order_id": o["order_id"], "items": items, "total_inr": o["total_inr"], "status": o["status"]}


def track_shipment(order_id: int) -> dict:
    """Full tracking timeline for an order."""
    with cursor() as (cur, ph):
        o = _order(cur, ph, order_id)
        if not o:
            return {"error": f"No order found with id {order_id}"}
        cur.execute(
            f"""SELECT event_time, location, event FROM tracking_events
                WHERE order_id = {ph} ORDER BY event_time""",
            (int(order_id),),
        )
        events = rows(cur)
    return {
        "order_id": o["order_id"], "status": o["status"], "courier": o["courier"],
        "tracking_no": o["tracking_no"], "eta_date": o["eta_date"], "events": events,
    }


def get_customer_orders(email: str) -> dict:
    """All orders of one customer. Needs their email (a name alone is not enough)."""
    email = _norm_email(email)
    if "@" not in email:
        return {"error": "Please ask the customer for the email address they ordered with."}
    with cursor() as (cur, ph):
        cur.execute(f"SELECT customer_id, name FROM customers WHERE LOWER(email) = {ph}", (email,))
        c = one(cur)
        if not c:
            return {"error": "No customer found with that email."}
        cur.execute(
            f"""SELECT order_id, order_date, status, eta_date, total_inr
                FROM orders WHERE customer_id = {ph}
                ORDER BY order_date DESC LIMIT {MAX_ROWS}""",
            (c["customer_id"],),
        )
        orders = rows(cur)
    return {"customer_name": c["name"], "orders": orders}


def request_cancellation(order_id: int, email: str) -> dict:
    """Cancel an order that has not shipped yet. The email must match the order."""
    email = _norm_email(email)
    with cursor() as (cur, ph):
        cur.execute(
            f"""SELECT o.order_id, o.status, LOWER(c.email) AS email
                FROM orders o JOIN customers c ON c.customer_id = o.customer_id
                WHERE o.order_id = {ph}""",
            (int(order_id),),
        )
        o = one(cur)
        if not o:
            return {"error": f"No order found with id {order_id}"}
        if o["email"] != email:
            return {"error": "That email does not match this order, so it can't be cancelled."}
        if o["status"] not in CANCELLABLE:
            return {"error": f"Order {order_id} is '{o['status']}', so it can no longer be cancelled.",
                    "hint": "Delivered orders can be returned within 7 days." if o["status"] == "Delivered" else None}
        cur.execute(f"UPDATE orders SET status = 'Cancelled' WHERE order_id = {ph}", (int(order_id),))
    return {"order_id": int(order_id), "status": "Cancelled", "refund": "Full refund in 5–7 working days to the original payment method."}


def _int_prop(desc="The numeric order ID, e.g. 1004"):
    return {"type": "integer", "description": desc}


def _email_prop():
    return {"type": "string", "description": "The email address the customer ordered with"}


def _tool(name, description, props, required):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": props, "required": required},
    }}


TOOLS = [
    _tool("get_order_status", "Current status, courier, ETA and latest update for one order.", {"order_id": _int_prop()}, ["order_id"]),
    _tool("get_order_items", "Products, quantities and prices in one order.", {"order_id": _int_prop()}, ["order_id"]),
    _tool("track_shipment", "Full step-by-step tracking history of one order.", {"order_id": _int_prop()}, ["order_id"]),
    _tool("get_customer_orders", "List all orders of a customer. Requires the customer's email address.", {"email": _email_prop()}, ["email"]),
    _tool("request_cancellation", "Cancel an order that has not shipped yet. Only call after the customer clearly asks to cancel and gives the email they ordered with.",
          {"order_id": _int_prop(), "email": _email_prop()}, ["order_id", "email"]),
]

FUNCTION_MAP = {
    "get_order_status": get_order_status,
    "get_order_items": get_order_items,
    "track_shipment": track_shipment,
    "get_customer_orders": get_customer_orders,
    "request_cancellation": request_cancellation,
}
