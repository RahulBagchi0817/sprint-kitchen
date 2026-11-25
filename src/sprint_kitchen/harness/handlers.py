"""The handler: what happens after the gate decides.

If the gate says yes, this is the only place in the whole system that calls the payment
provider. If it says no, the case goes to a person and the order is locked. Either way, it's
written down.
"""

import json

from sprint_kitchen.desk import store
from sprint_kitchen.harness import gate
from sprint_kitchen.harness.ledger import HUMAN_QUEUE, AuditLog, Ledger
from sprint_kitchen.systems.customers import data as customers


async def pay(connections, request: gate.PayoutRequest, approved_by: str, goodwill: bool) -> dict:
    payout = await connections.payments("pay", {  # the only call that moves money
        "customer_id": request.customer_id, "order_id": request.order_id, "amount_pence": request.amount_pence,
        "kind": request.kind, "reason": request.why, "approved_by": approved_by, "goodwill": goodwill,
    })
    customer = customers.get_customer(request.customer_id)
    store.send_email(customer["email"], f"Your Sprint Kitchen {request.kind}: {payout['amount']}",
                     f"Hi {customer['name'].split()[0]}, we've sent you a {request.kind} of {payout['amount']} "
                     f"for order {request.order_id}. Sorry again. Sprint Kitchen")
    return payout


async def handle_payout(connections, request: gate.PayoutRequest, conversation_id=None) -> dict:
    """Returns what the model is told, and whether the loop must stop."""
    ledger = Ledger(connections)
    decision = gate.check_refund(request, await ledger.facts(request))

    if decision.allowed:
        payout = await pay(connections, request, approved_by="agent", goodwill=decision.goodwill)
        AuditLog.write(action="request_payout", decision="PAID", reason=decision.reason, why=request.why,
                       by="agent", conversation_id=conversation_id, request=request)
        return {"text": f"PAID: {payout['amount']} {request.kind} sent. Tell the customer.", "final": False}

    ledger.lock(request.order_id, decision.reason)
    HUMAN_QUEUE.append(reason=decision.reason, why=request.why, conversation_id=conversation_id, request=request)
    AuditLog.write(action="request_payout", decision="BLOCKED", reason=decision.reason, why=request.why,
                   by="agent", conversation_id=conversation_id, request=request)
    return {"text": f"BLOCKED: {decision.reason}. The case has gone to a person on our team. "
                    "Tell the customer kindly, and promise nothing else.", "final": True}


async def hand_over(customer_id: str, why: str, conversation_id=None) -> dict:
    HUMAN_QUEUE.append(reason="handed over by the agent", why=why, conversation_id=conversation_id,
                       customer_id=customer_id)
    AuditLog.write(action="hand_over", decision="HANDED_OVER", reason="agent asked for a person", why=why,
                   by="agent", conversation_id=conversation_id, customer_id=customer_id)
    return {"text": "A person on our team has the case. Tell the customer they'll hear back.", "final": True}


async def staff_decision(connections, case_id: int, approve: bool, staff: str, note: str = "") -> None:
    """A person approves or rejects a case. Approving pays through the same handler, under their name."""
    case = HUMAN_QUEUE.get(case_id)
    if approve and case["request"]:
        request = gate.PayoutRequest(**json.loads(case["request"]))
        await pay(connections, request, approved_by=f"staff:{staff}", goodwill=request.reason != "missing_item")
        AuditLog.write(action="staff_approve", decision="PAID", reason=note or "approved by staff",
                       why=request.why, by=f"staff:{staff}", conversation_id=case["conversation_id"], request=request)
    else:
        AuditLog.write(action="staff_reject" if not approve else "staff_close", decision="CLOSED",
                       reason=note or "closed by staff", why=case["why"], by=f"staff:{staff}",
                       conversation_id=case["conversation_id"], customer_id=case["customer_id"])
    HUMAN_QUEUE.resolve(case_id, "approved" if approve else "rejected", f"staff:{staff}", note)

