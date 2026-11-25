"""Everything the model is allowed to do with money: ask, or hand over. That's it.

The line that isn't here is the important one. There is no pay tool. The model has no payment
key. It can't send money, however hard it tries.
"""

TOOLS = [
    {
        "name": "request_payout",
        "description": "Ask for a refund or voucher for the signed-in customer. Our checks decide, not you.",
        "input_schema": {"type": "object", "properties": {
            "order_id": {"type": "string"},
            "amount": {"type": "number", "description": "Amount in pounds, for example 12.50."},
            "kind": {"type": "string", "enum": ["refund", "voucher"]},  # a voucher is still money
            "reason": {"type": "string", "enum": ["late_order", "missing_item"]},
            "why": {"type": "string", "description": "One line: why you are asking. This is logged."},
        }, "required": ["order_id", "amount", "kind", "reason", "why"]},
    },
    {
        "name": "hand_over",
        "description": "Pass the case to a person on our support team, with one line on why.",
        "input_schema": {"type": "object", "properties": {
            "why": {"type": "string"},
        }, "required": ["why"]},
    },
    # {"name": "pay"}  <- not here, on purpose.
]
