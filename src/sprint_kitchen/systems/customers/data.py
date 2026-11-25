"""Customers system: profiles and contact details."""

from sprint_kitchen.systems._db import connect

SCHEMA = """
CREATE TABLE customers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    address TEXT NOT NULL,
    joined TEXT NOT NULL,
    is_cast INTEGER NOT NULL DEFAULT 0  -- 1 for the named characters used in the videos
);
"""


def get_customer(customer_id: str) -> dict | None:
    with connect("customers") as conn:
        row = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
        return dict(row) if row else None


def all_customers() -> list[dict]:
    with connect("customers") as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM customers ORDER BY is_cast DESC, id")]
