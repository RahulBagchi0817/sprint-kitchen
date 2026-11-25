"""Payments system: a fake payment provider. Every payout is a row; no real money moves."""

from datetime import datetime

from sprint_kitchen.systems._db import connect, pounds

SCHEMA = """
CREATE TABLE payouts (
    id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    kind TEXT NOT NULL,  -- refund or voucher
    amount_pence INTEGER NOT NULL,
    at TEXT NOT NULL,
    approved_by TEXT NOT NULL,  -- agent, staff:<name>, or history (seed data)
    reason TEXT NOT NULL DEFAULT '',
    goodwill INTEGER NOT NULL DEFAULT 1  -- 0 for missing-item refunds, which don't count towards the monthly limit
);
"""


def _next_id(conn) -> str:
    count = conn.execute("SELECT COUNT(*) FROM payouts").fetchone()[0]
    return f"P-{count + 1:04d}"


def pay(customer_id: str, order_id: str, amount_pence: int, kind: str, at: datetime, approved_by: str,
        reason: str = "", goodwill: bool = True) -> dict:
    """Send money. The provider does what it is told: it checks nothing."""
    with connect("payments") as conn:
        payout = {
            "id": _next_id(conn), "customer_id": customer_id, "order_id": order_id, "kind": kind,
            "amount_pence": amount_pence, "at": at.isoformat(timespec="minutes"), "approved_by": approved_by,
            "reason": reason, "goodwill": int(goodwill),
        }
        conn.execute(
            "INSERT INTO payouts VALUES (:id, :customer_id, :order_id, :kind, :amount_pence, :at, :approved_by,"
            " :reason, :goodwill)", payout,
        )
    payout["amount"] = pounds(amount_pence)
    return payout


def payouts_for(customer_id: str) -> list[dict]:
    with connect("payments") as conn:
        rows = conn.execute("SELECT * FROM payouts WHERE customer_id = ? ORDER BY at DESC", (customer_id,))
        return [dict(r) | {"amount": pounds(r["amount_pence"])} for r in rows]


def all_payouts() -> list[dict]:
    with connect("payments") as conn:
        rows = conn.execute("SELECT * FROM payouts ORDER BY at DESC")
        return [dict(r) | {"amount": pounds(r["amount_pence"])} for r in rows]
