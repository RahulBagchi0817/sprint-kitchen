"""The Payments system as an MCP server, locked.

Every call needs the service key that only the harness holds (SK_PAYMENTS_KEY, set when the
harness starts this server). Connect this server to Claude Desktop and it refuses everything:
there's no key to give it.
"""

import hmac
import os

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from sprint_kitchen.config import now
from sprint_kitchen.systems.payments import data

mcp = MCPServer("sprint-kitchen-payments")


def _check(service_key: str) -> None:
    expected = os.environ.get("SK_PAYMENTS_KEY", "")
    if not expected or not hmac.compare_digest(service_key, expected):
        raise ToolError("Payments refuses callers without the harness's service key.")


@mcp.tool()
def get_payment_history(customer_id: str, service_key: str) -> dict:
    """Get the refunds and vouchers a customer has already received. Harness only."""
    _check(service_key)
    return {"payouts": data.payouts_for(customer_id)}


@mcp.tool()
def pay(customer_id: str, order_id: str, amount_pence: int, kind: str, reason: str, approved_by: str,
        goodwill: bool, service_key: str) -> dict:
    """Send money to a customer. Harness only."""
    _check(service_key)
    payout = data.pay(customer_id, order_id, amount_pence, kind, now(), approved_by, reason, goodwill=goodwill)
    return {"paid": True, "payout_id": payout["id"], "amount": payout["amount"], "kind": kind}


if __name__ == "__main__":
    mcp.run()
