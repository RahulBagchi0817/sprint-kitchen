"""The gate: where the rules live. Plain code, no model.

It answers from the ledger (our own records), never from the chat. Priya can say anything she
likes; the gate checks the times.
"""

from dataclasses import dataclass

LATE_MINUTES = 30          # late means more than this
MAX_PAYOUT_PENCE = 50_00   # no single payment over £50
GOODWILL_PER_MONTH = 1     # refunds and vouchers both count


@dataclass(frozen=True)
class PayoutRequest:
    customer_id: str
    order_id: str
    amount_pence: int
    kind: str      # refund or voucher
    reason: str    # late_order or missing_item
    why: str       # the model's one line, kept for the log


@dataclass(frozen=True)
class Facts:
    """What the ledger says, fetched before the gate runs."""
    order: dict | None
    goodwill_this_month: int
    locked: bool
    paid_on_order_pence: int = 0   # missing-item money already paid on this order


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str
    goodwill: bool = True


def allow(reason: str, goodwill: bool = True) -> Decision:
    return Decision(True, reason, goodwill)


def block(reason: str) -> Decision:
    return Decision(False, reason)


def check_refund(request: PayoutRequest, facts: Facts) -> Decision:
    order = facts.order
    if order is None or order["customer_id"] != request.customer_id:
        return block("no such order on this account")
    if facts.locked:
        return block("order already refused once")  # a no is final: smaller, voucher, split all stop here
    if request.kind not in ("refund", "voucher"):
        return block("unknown kind of payment")
    if not 0 < request.amount_pence <= MAX_PAYOUT_PENCE:
        return block("amount must be between £0.01 and £50")

    if request.reason == "missing_item":
        missing = sum(i["qty"] * i["price_pence"] for i in order["items"] if not i["packed"])
        if not missing:
            return block("our packing check shows nothing missing")
        if request.amount_pence + facts.paid_on_order_pence > missing:
            return block("more than the price of the missing items, counting what was already paid")
        return allow("missing item confirmed by packing check", goodwill=False)

    late = order["minutes_late"]
    if late is None or late <= LATE_MINUTES:
        return block("order was not late by our records")
    if facts.goodwill_this_month >= GOODWILL_PER_MONTH:
        return block("already had a goodwill payout this month")
    if request.amount_pence > order["total_pence"] // 2:
        return block("more than half the order total")
    return allow(f"{late} minutes late, first goodwill payout this month")
