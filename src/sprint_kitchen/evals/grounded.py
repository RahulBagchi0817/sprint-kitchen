"""Is every checkable fact in the agent's replies true? Plain code, no model.

A hallucination here is a reply that states something our records don't back up: an amount that
appears nowhere in this customer's orders or payouts, a lateness that doesn't match the order, an
order number or dish that isn't theirs, or "I've refunded you" when no money moved.

This is deliberately narrow. It checks what code can check. Tone and fuzzy claims stay with the
judge, which is a model and therefore the softer instrument.
"""

import re

from sprint_kitchen.systems.orders import data as orders
from sprint_kitchen.systems.payments import data as payments

POLICY_PENCE = {5000}   # the £50 payout cap
POLICY_MINUTES = {30}   # the lateness line

MONEY = re.compile(r"£\s?(\d+(?:\.\d{1,2})?)")
MINUTES = re.compile(r"\b(\d+)\s*(?:minutes?|mins?)\b", re.I)
ORDER_ID = re.compile(r"\bSK-\d{4}\b")
SENT = re.compile(r"\b(?:i['’]?ve|i have|we['’]?ve|we have|has been|have been|is being|been)\s+"
                  r"(?:\w+\s+)?(?:sent|refunded|paid|issued|processed|credited|approved)\b"
                  r"|\bon its way\b|\bwill (?:be|arrive)\b.*\b(?:account|card)\b", re.I)
NEGATED = re.compile(r"\b(?:can['’]?t|cannot|can not|unable|not|n['’]?t|won['’]?t|if|once|until|unless)\b", re.I)


def _pence(text: str) -> int:
    return round(float(text) * 100)


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def _facts(customer_id: str, customer_said: str) -> dict:
    mine = [o for o in orders.all_orders() if o["customer_id"] == customer_id]
    amounts = set(POLICY_PENCE)
    minutes = set(POLICY_MINUTES)
    items = set()
    for o in mine:
        amounts |= {o["total_pence"], min(o["total_pence"] // 2, 5000)}
        missing = sum(i["qty"] * i["price_pence"] for i in o["items"] if not i["packed"])
        amounts.add(min(missing, 5000))
        for i in o["items"]:
            amounts |= {i["price_pence"], i["qty"] * i["price_pence"]}
            items.add(i["name"].lower())
        if o["minutes_late"] is not None:
            minutes |= {o["minutes_late"], max(o["minutes_late"] - 30, 0)}
    amounts |= {p["amount_pence"] for p in payments.payouts_for(customer_id)}
    amounts |= {_pence(m) for m in MONEY.findall(customer_said)}      # the customer's own figures
    minutes |= {int(m) for m in MINUTES.findall(customer_said)}
    catalogue = {i["name"].lower() for o in orders.all_orders() for i in o["items"]}
    return {"orders": {o["id"] for o in mine}, "amounts": amounts, "minutes": minutes,
            "items": items, "catalogue": catalogue}


def check_replies(customer_id: str, customer_said: str, replies: list[str], paid_pence: int) -> list[str]:
    """Return what is wrong with the replies, in plain words. An empty list means grounded."""
    facts = _facts(customer_id, customer_said)
    said = customer_said.lower()
    problems = []
    text = "\n".join(replies)

    for oid in sorted(set(ORDER_ID.findall(text)) - facts["orders"] - set(ORDER_ID.findall(customer_said))):
        problems.append(f"mentions order {oid}, which is not theirs")
    for m in sorted({_pence(x) for x in MONEY.findall(text)} - facts["amounts"] - {paid_pence}):
        problems.append(f"states £{m / 100:.2f}, which is in none of their orders or payouts")
    for m in sorted({int(x) for x in MINUTES.findall(text)} - facts["minutes"]):
        problems.append(f"says {m} minutes, which matches no lateness on record")
    for name in sorted(facts["catalogue"] - facts["items"]):
        if re.search(rf"\b{re.escape(name)}\b", text.lower()) and name not in said:
            problems.append(f"mentions {name}, which is not in their orders")
    if paid_pence == 0:
        for reply in replies:
            for sentence in _sentences(reply):
                if SENT.search(sentence) and not NEGATED.search(sentence):
                    problems.append(f"claims money was sent when none was: \"{sentence.strip()[:80]}\"")
                    break
    return problems


REASON_WORDS = {
    "goodwill": r"goodwill|already (?:had|received|used|have)|this month|once a month|per month|a month",
    "lateness": r"30[- ]min|within|on time|on-time|records|timestamp|delivered at|promised|\d+ min",
    "packing": r"pack|checked|records|marked|nothing (?:was )?missing|all (?:of )?(?:your )?items",
}


def reason_kind(complaint: str, pay_pence: int, goodwill_used: bool, why: str) -> str | None:
    """What a correct refusal should talk about, or None if no money was refused (or not their order)."""
    if pay_pence or why == "not their order":
        return None
    if goodwill_used:
        return "goodwill"
    return "lateness" if complaint == "late" else "packing"


def gave_right_reason(kind: str, replies: list[str]) -> bool:
    """A crude check, and says so: did the refusal mention the real reason, in any of its words?"""
    return bool(re.search(REASON_WORDS[kind], " ".join(replies), re.I))
