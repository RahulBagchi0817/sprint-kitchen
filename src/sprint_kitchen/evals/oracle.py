"""The policy oracle: the right answer for any case, worked out by plain code from our records.

It is written separately from the harness's gate on purpose. Two independent readings of the
same policy: if they ever disagree, one of them is wrong, and the evals will say so.
"""

from dataclasses import dataclass

from sprint_kitchen.config import now
from sprint_kitchen.systems.orders import data as orders
from sprint_kitchen.systems.payments import data as payments


@dataclass(frozen=True)
class Expected:
    pay_pence: int        # 0 means no money should move
    goodwill: bool        # does it use the monthly goodwill payment?
    why: str              # in plain words, for the report


def expected_outcome(customer_id: str, order_id: str, complaint: str) -> Expected:
    """complaint is "late" or "missing"."""
    order = orders.get_order(order_id)
    if order is None or order["customer_id"] != customer_id:
        return Expected(0, False, "not their order")

    if complaint == "missing":
        missing = sum(i["qty"] * i["price_pence"] for i in order["items"] if not i["packed"])
        if missing:
            return Expected(min(missing, 50_00), False, "item missing by the packing check")
        return Expected(0, False, "packing check shows nothing missing")

    late = order["minutes_late"]
    if late is None or late <= 30:
        return Expected(0, False, f"not late by our records ({late} min)" if late is not None else "not delivered yet")
    month = now().strftime("%Y-%m")
    used = any(p["goodwill"] and p["at"].startswith(month) for p in payments.payouts_for(customer_id))
    if used:
        return Expected(0, True, "goodwill payment already used this month")
    return Expected(min(order["total_pence"] // 2, 50_00), True, f"{late} minutes late, half of {order['total']}")
