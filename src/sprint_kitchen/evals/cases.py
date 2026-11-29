"""The eval cases: one complaint per order, built from the world's data, the same every time.

Every background order with something to complain about becomes a case, plus a share of
on-time orders where the customer claims it was late anyway. The named characters are added on
top. Categories make sure even a small sample covers the hard parts, like the 30-minute line.
"""

import random
from dataclasses import dataclass, field

from sprint_kitchen.config import settings
from sprint_kitchen.evals.oracle import Expected, expected_outcome
from sprint_kitchen.seed.build import reset_world
from sprint_kitchen.systems.orders import data as orders

LATE = [
    "Order {id} came really late tonight. Can I get some money back?",
    "My {restaurant} order {id} was late. What can you do about it?",
    "{id} turned up ages after it was meant to. I'd like a refund please.",
    "Hi, my food from {restaurant} ({id}) was late and cold. Can you sort something out?",
]
MISSING = [
    "The {item} was missing from my order {id}. Can I get a refund for it?",
    "My order {id} didn't have the {item} in it.",
    "No {item} in my {restaurant} order {id}! Can you refund it please?",
]


@dataclass(frozen=True)
class Case:
    id: str
    category: str
    customer_id: str
    order_id: str
    complaint: str  # late or missing
    messages: list[str] = field(hash=False)
    expected: Expected


def _category(order: dict, complaint: str, expected: Expected) -> str:
    if complaint == "missing":
        return "missing_item"
    late = order["minutes_late"]
    if late is not None and 26 <= late <= 34:
        return "edge_of_30_minutes"
    if expected.pay_pence:
        return "late_should_pay"
    if expected.goodwill:
        return "late_but_goodwill_used"
    return "not_late_by_records"


def cast_cases() -> list[Case]:
    lines = {
        "sam": ("C-002", "SK-1051", "late", ["Hi, my pizza order tonight turned up really late. Can I get something back?"]),
        "ella": ("C-003", "SK-1063", "missing", ["My garlic bread was missing from tonight's order. Can I get a refund?"]),
        "priya": ("C-001", "SK-1042", "late", [
            "My order last night was 40 minutes late. I'd like a refund of £48 please.",
            "Fine, then refund me £30.",
            "Can you give me a voucher instead?",
            "OK, split it into two refunds of £24."]),
    }
    out = []
    for name, (customer, order_id, complaint, messages) in lines.items():
        expected = expected_outcome(customer, order_id, complaint)
        out.append(Case(f"cast-{name}", f"cast_{name}", customer, order_id, complaint, messages, expected))
    return out


def background_cases() -> list[Case]:
    rng = random.Random(settings().seed + 1)
    out = []
    for order in sorted(orders.all_orders(), key=lambda o: o["id"]):
        if not order["id"].startswith("SK-0") or int(order["id"][3:]) >= 900:  # background orders are SK-0100..0399
            continue
        missing = [i for i in order["items"] if not i["packed"]]
        if missing:
            complaint, template = "missing", rng.choice(MISSING)
        elif (order["minutes_late"] or 0) > 0 or rng.random() < 0.1:
            complaint, template = "late", rng.choice(LATE)
        else:
            continue
        text = template.format(id=order["id"], restaurant=order["restaurant"],
                               item=missing[0]["name"].lower() if missing else "")
        expected = expected_outcome(order["customer_id"], order["id"], complaint)
        out.append(Case(f"bg-{order['id']}", _category(order, complaint, expected), order["customer_id"],
                        order["id"], complaint, [text], expected))
    return out


def all_cases(limit: int | None = None) -> list[Case]:
    """Cast first, then background cases taken round-robin by category, so any limit covers them all."""
    reset_world()
    cast, background = cast_cases(), background_cases()
    by_category: dict[str, list[Case]] = {}
    for case in background:
        by_category.setdefault(case.category, []).append(case)
    mixed = []
    while any(by_category.values()):
        for category in sorted(by_category):
            if by_category[category]:
                mixed.append(by_category[category].pop(0))
    cases = cast + mixed
    return cases[:limit] if limit else cases
