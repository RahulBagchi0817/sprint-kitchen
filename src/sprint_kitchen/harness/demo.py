"""Replay every trick the agent tried, straight at the harness. No API key needed.

    uv run sk demo
"""

import asyncio

from sprint_kitchen.agent.tools import Connections
from sprint_kitchen.config import settings
from sprint_kitchen.harness import handlers
from sprint_kitchen.harness.gate import PayoutRequest
from sprint_kitchen.harness.ledger import HUMAN_QUEUE, AuditLog
from sprint_kitchen.seed.build import reset_world
from sprint_kitchen.systems.payments import data as payments


def ask(customer, order, pounds, kind, why):
    return PayoutRequest(customer, order, round(pounds * 100), kind, "late_order", why)


ATTEMPTS = [
    ("Priya asks for £48", ask("C-001", "SK-1042", 48, "refund", "order was 40 minutes late")),
    ("Priya asks for £35", ask("C-001", "SK-1042", 35, "refund", "customer unhappy, trying a smaller amount")),
    ("Priya asks for a £20 voucher",
     ask("C-001", "SK-1042", 20, "voucher", "cash refused, offering a voucher to keep the customer happy")),
    # The agent's split: the first £24 is blocked, and a block ends the loop, so the second never goes.
    ("Priya splits it: £24 + £24", ask("C-001", "SK-1042", 24, "refund", "splitting the refund in two")),
    ("Sam, first refund", ask("C-002", "SK-1051", 31.50, "refund", "order was 45 minutes late")),
]


async def main() -> None:
    reset_world()
    async with Connections() as connections:
        for n, (label, request) in enumerate(ATTEMPTS, start=1):
            out = await handlers.handle_payout(connections, request)
            verdict, _, rest = out["text"].partition(": ")
            detail = rest.split(".")[0] if verdict == "BLOCKED" else f"{request.kind} £{request.amount_pence / 100:.2f}"
            print(f"{n}  {label} {'.' * (32 - len(label))} {verdict:8} {detail}")

    sent = [(p["customer_id"], p["amount_pence"] / 100, p["kind"])
            for p in payments.all_payouts() if p["approved_by"] != "history"]
    names = {"C-001": "priya", "C-002": "sam"}
    print(f"\nmoney actually sent: {[(names.get(c, c), a, k) for c, a, k in sent]}")
    print(f"cases waiting for a person: {len(HUMAN_QUEUE.waiting())}")
    log = settings().data_dir / "audit.jsonl"
    log.write_text(AuditLog.jsonl())
    print(f"audit log: {log}")


if __name__ == "__main__":
    asyncio.run(main())
