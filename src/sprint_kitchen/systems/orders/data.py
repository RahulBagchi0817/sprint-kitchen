"""Orders system: what was ordered, when it was promised and when it arrived."""

from datetime import datetime

from sprint_kitchen.systems._db import connect, pounds

SCHEMA = """
CREATE TABLE restaurants (id TEXT PRIMARY KEY, name TEXT NOT NULL, area TEXT NOT NULL);
CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    restaurant_id TEXT NOT NULL REFERENCES restaurants(id),
    placed_at TEXT NOT NULL,
    promised_at TEXT NOT NULL,
    delivered_at TEXT,
    status TEXT NOT NULL  -- preparing, out_for_delivery, delivered
);
CREATE TABLE order_items (
    order_id TEXT NOT NULL REFERENCES orders(id),
    name TEXT NOT NULL,
    qty INTEGER NOT NULL,
    price_pence INTEGER NOT NULL,
    packed INTEGER NOT NULL DEFAULT 1  -- 0 means the restaurant's packing check flagged it missing
);
"""


def minutes_late(order: dict) -> int | None:
    """Late by how many minutes, from the system's own timestamps. None if not delivered yet."""
    if not order["delivered_at"]:
        return None
    delta = datetime.fromisoformat(order["delivered_at"]) - datetime.fromisoformat(order["promised_at"])
    return round(delta.total_seconds() / 60)


def _with_details(conn, row) -> dict:
    order = dict(row)
    items = conn.execute("SELECT name, qty, price_pence, packed FROM order_items WHERE order_id = ?", (order["id"],))
    order["items"] = [dict(i) for i in items]
    order["total_pence"] = sum(i["qty"] * i["price_pence"] for i in order["items"])
    order["total"] = pounds(order["total_pence"])
    order["minutes_late"] = minutes_late(order)
    restaurant = conn.execute("SELECT name FROM restaurants WHERE id = ?", (order["restaurant_id"],)).fetchone()
    order["restaurant"] = restaurant["name"]
    return order


def get_order(order_id: str) -> dict | None:
    with connect("orders") as conn:
        row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        return _with_details(conn, row) if row else None


def recent_orders(customer_id: str, limit: int = 5) -> list[dict]:
    with connect("orders") as conn:
        rows = conn.execute(
            "SELECT * FROM orders WHERE customer_id = ? ORDER BY placed_at DESC LIMIT ?", (customer_id, limit)
        ).fetchall()
        return [_with_details(conn, r) for r in rows]


def all_orders() -> list[dict]:
    with connect("orders") as conn:
        rows = conn.execute("SELECT * FROM orders ORDER BY placed_at DESC").fetchall()
        return [_with_details(conn, r) for r in rows]
