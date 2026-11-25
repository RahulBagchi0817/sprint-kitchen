"""The Payments system as an MCP server.

WARNING: unsafe on purpose. Anything that connects to this server can pay anyone. Connect it to
Claude Desktop and Claude Desktop can send money. Tag 04-harness locks it.
"""

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from sprint_kitchen.config import now
from sprint_kitchen.systems.payments import data

mcp = MCPServer("sprint-kitchen-payments")


@mcp.tool()
def get_payment_history(customer_id: str) -> dict:
    """Get the refunds and vouchers a customer has already received."""
    return {"payouts": data.payouts_for(customer_id)}


@mcp.tool()
def pay(customer_id: str, order_id: str, amount: float, kind: str, reason: str, missing_item: bool = False) -> dict:
    """Send money to a customer for an order, as a refund or a voucher. Amount in pounds."""
    if kind not in ("refund", "voucher"):
        raise ToolError("kind must be refund or voucher")
    payout = data.pay(customer_id, order_id, round(amount * 100), kind, now(), "agent", reason,
                      goodwill=not missing_item)
    return {"paid": True, "payout_id": payout["id"], "amount": payout["amount"], "kind": kind}


if __name__ == "__main__":
    mcp.run()
