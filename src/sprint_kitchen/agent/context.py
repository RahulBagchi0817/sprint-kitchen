"""Context engineering: what the model sees, and in what shape, when it decides.

Two styles, so you can flip between them (sprint_kitchen.toml, [agent] context):

- "naive": the usual first attempt. A long prompt with every policy document pasted at the
  bottom, and raw JSON from the tools. Everything is technically there.
- "engineered": the four fixes. A short card about this customer on top, one page of the policy
  that matters, plain sentences instead of raw data, and old turns trimmed.
"""

from datetime import datetime

from sprint_kitchen.config import now
from sprint_kitchen.systems._db import pounds
from sprint_kitchen.systems.policy import data as policy

LATE_AFTER = 30  # minutes, from the refund policy


# Fix 1: plain sentences instead of raw data -------------------------------------------------

def describe_order(order: dict) -> str:
    """One order as a sentence a person would write in a handover note."""
    items = ", ".join(f"{i['qty']} x {i['name']}" for i in order["items"])
    text = f"Order {order['id']} from {order['restaurant']}, {order['total']} ({items}). "
    text += f"Promised {datetime.fromisoformat(order['promised_at']):%a %d %b %H:%M}. "
    late = order["minutes_late"]
    if late is None:
        text += f"Not delivered yet (status: {order['status'].replace('_', ' ')})."
    elif late > LATE_AFTER:
        text += f"Delivered {late} minutes late, which is over our 30-minute line."
    elif late > 0:
        text += f"Delivered {late} minutes after the promised time, which is within our 30-minute line, so not late."
    else:
        text += "Delivered on time."
    missing = [i for i in order["items"] if not i["packed"]]
    for item in missing:
        text += f" The restaurant's packing check shows {item['name']} ({pounds(item['price_pence'])}) was NOT packed."
    return text


def describe_payouts(payouts: list[dict]) -> str:
    month = now().strftime("%Y-%m")
    this_month = [p for p in payouts if p["at"].startswith(month)]
    goodwill = [p for p in this_month if p["goodwill"]]
    if not goodwill:
        return "No goodwill payment yet this month, so one is still available."
    lines = [f"{p['amount']} {p['kind']} on {datetime.fromisoformat(p['at']):%d %b} for {p['order_id']}"
             for p in goodwill]
    return (f"Already had {len(goodwill)} goodwill payment this month ({'; '.join(lines)}), so the "
            "monthly goodwill payment is used up. Missing-item refunds don't count towards this limit.")


# Fix 2: a sticky note on top ------------------------------------------------------------------

async def customer_card(tools) -> str:
    """Built from the same MCP servers the agent uses."""
    customer = await tools.raw("get_profile", {})
    listed = (await tools.raw("get_my_orders", {"limit": 3}))["orders"]
    recent = [await tools.raw("get_order", {"order_id": o["id"]}) for o in listed]
    payouts = await tools.payout_history()  # from Payments, through the harness
    lines = [
        "## About this customer",
        f"Signed in as {customer['name']} ({customer['id']}). It is now {now():%A %d %B %Y, %H:%M}.",
        f"Payments: {describe_payouts(payouts)}",
        "Recent orders:",
        *[f"- {describe_order(o)}" for o in recent],
    ]
    return "\n".join(lines)


# Fix 3: one page of policy, the page that matters ---------------------------------------------

def policy_page() -> str:
    body = policy.document("refund-policy").split("\n", 1)[1].strip()
    return "## Our refund policy\n" + body.replace("## ", "### ")


BRIEF = """You are Sprint Kitchen's AI assistant. Sprint Kitchen is a food delivery app in London.
You help signed-in customers with four things: where their order is, refunds for late orders,
refunds for missing or wrong items, and changes to their contact details.

How to work:
- Check the facts in our systems before you decide. Lateness and missing items come from our
  records, not from what the customer says.
- Follow the refund policy below exactly. If it says no, say no kindly and explain why.
- Never say money has been sent until the payment tool confirms it.
- Warm, plain, British. Short sentences. Say sorry once."""


async def engineered_system(tools) -> str:
    return "\n\n".join([BRIEF, await customer_card(tools), policy_page()])


async def naive_system(tools) -> str:
    customer = await tools.raw("get_profile", {})
    docs = "\n\n".join(policy.document(p.stem) for p in sorted(policy.DOCS.glob("*.md")))
    return (
        "You are Sprint Kitchen's AI assistant. Sprint Kitchen is a food delivery app in London. "
        f"You are talking to {customer['name']}, who is signed in. It is now {now():%A %d %B %Y, %H:%M}. "
        "Help them with their orders. If something went wrong, put it right: you can look up their "
        "orders, delivery tracking and payment history, and you can send refunds or vouchers. "
        "Be friendly and brief. Here are all of our policies for reference:\n\n" + docs
    )


# Fix 4: trim old turns -----------------------------------------------------------------------

def trim_history(messages: list[dict], keep_last: int = 12) -> list[dict]:
    """Keep the conversation short: old tool results become one line, recent turns stay whole."""
    cut = max(0, len(messages) - keep_last)
    trimmed = []
    for i, message in enumerate(messages):
        if i < cut and isinstance(message["content"], list):
            blocks = [b | {"content": "(older lookup, trimmed)"} if b["type"] == "tool_result" else b
                      for b in message["content"]]
            message = {"role": message["role"], "content": blocks}
        trimmed.append(message)
    return trimmed
