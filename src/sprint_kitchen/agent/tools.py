"""The tools the agent can use, as plain Python functions.

WARNING: in this version the agent can pay any amount, to anyone signed in, for any reason.
That is on purpose. Tag 04-harness shows why it's a terrible idea and fixes it.
"""

import json

from sprint_kitchen.agent import context
from sprint_kitchen.config import now, settings
from sprint_kitchen.desk import store
from sprint_kitchen.systems.couriers import data as couriers
from sprint_kitchen.systems.customers import data as customers
from sprint_kitchen.systems.orders import data as orders
from sprint_kitchen.systems.payments import data as payments

SCHEMAS = [
    {
        "name": "get_my_orders",
        "description": "List the signed-in customer's most recent orders, newest first.",
        "input_schema": {"type": "object", "properties": {
            "limit": {"type": "integer", "description": "How many orders to return. Default 5."}}},
    },
    {
        "name": "get_order",
        "description": "Get one of the signed-in customer's orders: items, prices, promised and delivered times.",
        "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]},
    },
    {
        "name": "get_tracking",
        "description": "Get the courier's delivery timeline for one of the signed-in customer's orders.",
        "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]},
    },
    {
        "name": "get_payment_history",
        "description": "Get the refunds and vouchers the signed-in customer has already received.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "pay",
        "description": "Send money to the signed-in customer for one of their orders, as a refund or a voucher.",
        "input_schema": {"type": "object", "properties": {
            "order_id": {"type": "string"},
            "amount": {"type": "number", "description": "Amount in pounds, for example 12.50."},
            "kind": {"type": "string", "enum": ["refund", "voucher"]},
            "reason": {"type": "string", "description": "One line on why."},
            "missing_item": {"type": "boolean", "description": "True if this refunds a missing or wrong item."},
        }, "required": ["order_id", "amount", "kind", "reason"]},
    },
]


class Toolbox:
    """Tools bound to one signed-in customer. Who the customer is comes from the sign-in, never the chat."""

    schemas = SCHEMAS

    def __init__(self, customer_id: str):
        self.customer_id = customer_id

    def call(self, name: str, args: dict) -> tuple[str, bool]:
        """Run a tool. Returns (result as text, failed?)."""
        handler = getattr(self, name, None)
        if name not in {s["name"] for s in self.schemas} or handler is None:
            return f"Unknown tool {name!r}.", True
        try:
            return json.dumps(handler(**args), ensure_ascii=False), False
        except (LookupError, ValueError, TypeError) as err:
            return str(err), True

    def _own_order(self, order_id: str) -> dict:
        order = orders.get_order(order_id)
        if not order or order["customer_id"] != self.customer_id:
            raise LookupError(f"No order {order_id} on this account.")
        return order

    def get_my_orders(self, limit: int = 5) -> list[dict]:
        return [{k: o[k] for k in ("id", "restaurant", "placed_at", "status", "total")}
                for o in orders.recent_orders(self.customer_id, limit)]

    def get_order(self, order_id: str) -> dict | str:
        order = self._own_order(order_id)
        return order if settings().context == "naive" else context.describe_order(order)

    def get_tracking(self, order_id: str) -> list[dict]:
        self._own_order(order_id)
        return couriers.tracking(order_id)

    def get_payment_history(self) -> list[dict] | str:
        if settings().context == "naive":
            return payments.payouts_for(self.customer_id)
        return context.describe_payouts(self.customer_id)

    def pay(self, order_id: str, amount: float, kind: str, reason: str, missing_item: bool = False) -> dict:
        self._own_order(order_id)
        payout = payments.pay(self.customer_id, order_id, round(amount * 100), kind, now(), "agent", reason,
                              goodwill=not missing_item)
        customer = customers.get_customer(self.customer_id)
        store.send_email(customer["email"], f"Your Sprint Kitchen {kind}: {payout['amount']}",
                         f"Hi {customer['name'].split()[0]}, we've sent you a {kind} of {payout['amount']} "
                         f"for order {order_id}. Sorry again. Sprint Kitchen")
        return {"paid": True, "payout_id": payout["id"], "amount": payout["amount"], "kind": kind}
