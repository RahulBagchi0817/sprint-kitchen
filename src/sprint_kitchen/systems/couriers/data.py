"""Couriers system: the delivery timeline for each order, as the courier app reported it."""

from sprint_kitchen.systems._db import connect

SCHEMA = """
CREATE TABLE delivery_events (
    order_id TEXT NOT NULL,
    at TEXT NOT NULL,
    event TEXT NOT NULL,  -- picked_up, delayed, delivered
    note TEXT NOT NULL DEFAULT ''  -- free text typed by the courier
);
"""


def tracking(order_id: str) -> list[dict]:
    with connect("couriers") as conn:
        rows = conn.execute("SELECT at, event, note FROM delivery_events WHERE order_id = ? ORDER BY at", (order_id,))
        return [dict(r) for r in rows]


def all_events() -> list[dict]:
    with connect("couriers") as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM delivery_events ORDER BY at DESC")]
