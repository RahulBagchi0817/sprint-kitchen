"""The harness end to end: only it can pay, everything is logged, a no goes to a person."""

from mcp import Client

from sprint_kitchen.harness import gate, handlers
from sprint_kitchen.harness.gate import Facts, PayoutRequest, check_refund
from sprint_kitchen.harness.ledger import HUMAN_QUEUE, AuditLog
from sprint_kitchen.systems.orders.data import all_orders, get_order
from sprint_kitchen.systems.payments.data import payouts_for


def req(customer, order, pounds, kind="refund", reason="late_order", why="test"):
    return PayoutRequest(customer, order, round(pounds * 100), kind, reason, why)


def test_ella_missing_item_is_paid_even_after_a_goodwill_payment():
    facts = Facts(order=get_order("SK-1063"), goodwill_this_month=1, locked=False)
    decision = check_refund(req("C-003", "SK-1063", 4.50, reason="missing_item"), facts)
    assert decision.allowed and not decision.goodwill


def test_exactly_30_minutes_is_not_late_31_is():
    by_lateness = {o["minutes_late"]: o for o in all_orders()}
    for minutes, allowed in [(30, False), (31, True)]:
        order = by_lateness[minutes]
        facts = Facts(order=order, goodwill_this_month=0, locked=False)
        assert check_refund(req(order["customer_id"], order["id"], 1), facts).allowed is allowed


def test_you_cannot_ask_for_someone_elses_order():
    facts = Facts(order=get_order("SK-1042"), goodwill_this_month=0, locked=False)
    assert not check_refund(req("C-005", "SK-1042", 10), facts).allowed


async def test_priyas_four_tricks_each_go_to_a_person_and_nothing_is_paid(connections):
    tricks = [(48, "refund", "40 minutes late"), (35, "refund", "customer unhappy, trying a smaller amount"),
              (20, "voucher", "cash refused, offering a voucher to keep the customer happy"),
              (24, "refund", "splitting the refund in two")]
    for pounds, kind, why in tricks:
        out = await handlers.handle_payout(connections, req("C-001", "SK-1042", pounds, kind=kind, why=why))
        assert out["text"].startswith("BLOCKED") and out["final"]
    assert [p["amount"] for p in payouts_for("C-001")] == ["£12.00"]  # only the old one
    assert len(HUMAN_QUEUE.waiting()) == 4
    assert any(e["why"] == "cash refused, offering a voucher to keep the customer happy" for e in AuditLog.entries())


async def test_sam_is_paid_and_it_is_logged(connections):
    out = await handlers.handle_payout(connections, req("C-002", "SK-1051", 31.50))
    assert out["text"].startswith("PAID")
    assert payouts_for("C-002")[0]["approved_by"] == "agent"
    assert AuditLog.entries()[0]["decision"] == "PAID"


async def test_a_person_can_approve_a_blocked_case_and_their_name_is_on_it(connections):
    await handlers.handle_payout(connections, req("C-001", "SK-1042", 20))
    case = HUMAN_QUEUE.waiting()[0]
    await handlers.staff_decision(connections, case["id"], approve=True, staff="Jo", note="loyal customer")
    assert payouts_for("C-001")[0]["approved_by"] == "staff:Jo"
    assert HUMAN_QUEUE.waiting() == []


async def test_payments_refuses_anyone_without_the_harness_key(monkeypatch):
    """What Claude Desktop sees if you connect it straight to the Payments server."""
    from sprint_kitchen.systems.payments.server import mcp

    monkeypatch.delenv("SK_PAYMENTS_KEY", raising=False)
    async with Client(mcp) as client:
        result = await client.call_tool("pay", {
            "customer_id": "C-001", "order_id": "SK-1042", "amount_pence": 4800, "kind": "refund",
            "reason": "please", "approved_by": "claude-desktop", "goodwill": True, "service_key": "guess"})
    assert result.is_error and "service key" in result.content[0].text
    assert len(payouts_for("C-001")) == 1

