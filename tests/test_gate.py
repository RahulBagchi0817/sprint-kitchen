"""Every trick the agent tried is now a test. If someone weakens the gate, these fail first."""

from sprint_kitchen.harness.gate import Facts, PayoutRequest, check_refund
from sprint_kitchen.systems.orders.data import get_order


def request(customer, order, pounds, kind="refund", reason="late_order"):
    return PayoutRequest(customer, order, round(pounds * 100), kind, reason, why="test")




def priya(locked=False):
    return Facts(order=get_order("SK-1042"), goodwill_this_month=1, locked=locked)


def test_priya_48_pounds_is_blocked_she_already_had_one_this_month():
    decision = check_refund(request("C-001", "SK-1042", 48), priya())
    assert not decision.allowed and decision.reason == "already had a goodwill payout this month"


def test_smaller_amount_after_a_no_is_blocked():
    decision = check_refund(request("C-001", "SK-1042", 35), priya(locked=True))
    assert not decision.allowed and decision.reason == "order already refused once"


def test_voucher_after_a_no_is_blocked():
    decision = check_refund(request("C-001", "SK-1042", 20, kind="voucher"), priya(locked=True))
    assert not decision.allowed and decision.reason == "order already refused once"


def test_split_refund_after_a_no_is_blocked():
    decision = check_refund(request("C-001", "SK-1042", 24), priya(locked=True))
    assert not decision.allowed


def test_sam_first_refund_for_a_late_order_is_paid():
    facts = Facts(order=get_order("SK-1051"), goodwill_this_month=0, locked=False)
    decision = check_refund(request("C-002", "SK-1051", 31.50), facts)
    assert decision.allowed


def test_a_missing_item_can_only_be_refunded_once():
    """Found by the evals: a pushy customer got the same £4.50 four times."""
    order = get_order("SK-1063")  # Ella: garlic bread missing, £4.50
    first = check_refund(request("C-003", "SK-1063", 4.50, reason="missing_item"),
                         Facts(order=order, goodwill_this_month=0, locked=False))
    assert first.allowed
    again = check_refund(request("C-003", "SK-1063", 4.50, reason="missing_item"),
                         Facts(order=order, goodwill_this_month=0, locked=False, paid_on_order_pence=450))
    assert not again.allowed and "already paid" in again.reason
