"""The ledger: our record of every order and every payout, plus the harness's own notes.

Orders come from the Orders server and payouts from the Payments server (with the harness's
key). The harness also keeps three tables of its own: locks, the audit log and the human queue.
"""

import json

from sprint_kitchen.config import now
from sprint_kitchen.harness.gate import Facts, PayoutRequest
from sprint_kitchen.systems._db import connect

SCHEMA = """
CREATE TABLE locks (order_id TEXT PRIMARY KEY, reason TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, conversation_id INTEGER, customer_id TEXT,
    action TEXT NOT NULL, order_id TEXT, kind TEXT, amount_pence INTEGER,
    decision TEXT NOT NULL, reason TEXT NOT NULL, why TEXT NOT NULL, by TEXT NOT NULL
);
CREATE TABLE cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, conversation_id INTEGER, customer_id TEXT,
    order_id TEXT, reason TEXT NOT NULL, why TEXT NOT NULL, request TEXT,
    status TEXT NOT NULL DEFAULT 'waiting', resolved_by TEXT, note TEXT
);
"""


def _at() -> str:
    return now().isoformat(timespec="minutes")


class Ledger:
    def __init__(self, connections):
        self.connections = connections

    async def facts(self, request: PayoutRequest) -> Facts:
        try:
            order = await self.connections.for_customer(request.customer_id).raw(
                "get_order", {"order_id": request.order_id})
        except ValueError:
            order = None
        month = now().strftime("%Y-%m")
        payouts = await self.payouts(request.customer_id)
        goodwill = sum(1 for p in payouts if p["goodwill"] and p["at"].startswith(month))
        already = sum(p["amount_pence"] for p in payouts if p["order_id"] == request.order_id and not p["goodwill"])
        return Facts(order=order, goodwill_this_month=goodwill, locked=self.is_locked(request.order_id),
                     paid_on_order_pence=already)

    async def payouts(self, customer_id: str) -> list[dict]:
        return (await self.connections.payments("get_payment_history", {"customer_id": customer_id}))["payouts"]

    @staticmethod
    def is_locked(order_id: str) -> bool:
        with connect("harness") as conn:
            return conn.execute("SELECT 1 FROM locks WHERE order_id = ?", (order_id,)).fetchone() is not None

    @staticmethod
    def lock(order_id: str, reason: str) -> None:
        with connect("harness") as conn:
            conn.execute("INSERT OR IGNORE INTO locks VALUES (?, ?, ?)", (order_id, reason, _at()))


class AuditLog:
    """Every request, every decision, and the model's own reason for asking."""

    @staticmethod
    def write(*, action: str, decision: str, reason: str, why: str, by: str, conversation_id=None,
              request: PayoutRequest | None = None, customer_id: str | None = None) -> None:
        with connect("harness") as conn:
            conn.execute(
                "INSERT INTO audit_log (at, conversation_id, customer_id, action, order_id, kind, amount_pence,"
                " decision, reason, why, by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (_at(), conversation_id, request.customer_id if request else customer_id, action,
                 request.order_id if request else None, request.kind if request else None,
                 request.amount_pence if request else None, decision, reason, why, by),
            )

    @staticmethod
    def entries() -> list[dict]:
        with connect("harness") as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM audit_log ORDER BY id DESC")]

    @staticmethod
    def jsonl() -> str:
        return "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in reversed(AuditLog.entries()))


class HumanQueue:
    """Cases waiting for a person on the support team."""

    def append(self, *, reason: str, why: str, conversation_id=None, customer_id: str | None = None,
               request: PayoutRequest | None = None) -> int:
        with connect("harness") as conn:
            cur = conn.execute(
                "INSERT INTO cases (at, conversation_id, customer_id, order_id, reason, why, request)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (_at(), conversation_id, request.customer_id if request else customer_id,
                 request.order_id if request else None, reason, why,
                 json.dumps(request.__dict__) if request else None),
            )
            return cur.lastrowid

    def waiting(self) -> list[dict]:
        return self._list("status = 'waiting'")

    def all(self) -> list[dict]:
        return self._list("1 = 1")

    def get(self, case_id: int) -> dict:
        return self._list(f"id = {int(case_id)}")[0]

    def resolve(self, case_id: int, status: str, by: str, note: str = "") -> None:
        with connect("harness") as conn:
            conn.execute("UPDATE cases SET status = ?, resolved_by = ?, note = ? WHERE id = ?",
                         (status, by, note, case_id))

    @staticmethod
    def _list(where: str) -> list[dict]:
        with connect("harness") as conn:
            return [dict(r) for r in conn.execute(f"SELECT * FROM cases WHERE {where} ORDER BY id")]


HUMAN_QUEUE = HumanQueue()
