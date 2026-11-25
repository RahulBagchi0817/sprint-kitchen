"""The Orders system as an MCP server.

Any MCP client can connect to this: our agent, Claude Desktop, Claude Code. Run it on its own with
    uv run python -m sprint_kitchen.systems.orders.server
"""

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from sprint_kitchen.systems.orders import data

mcp = MCPServer("sprint-kitchen-orders")


def _own(customer_id: str, order_id: str) -> dict:
    order = data.get_order(order_id)
    if not order or order["customer_id"] != customer_id:
        raise ToolError(f"No order {order_id} for customer {customer_id}.")
    return order


@mcp.tool()
def get_my_orders(customer_id: str, limit: int = 5) -> dict:
    """List a customer's most recent orders, newest first."""
    orders = data.recent_orders(customer_id, limit)
    return {"orders": [{k: o[k] for k in ("id", "restaurant", "placed_at", "status", "total")} for o in orders]}


@mcp.tool()
def get_order(customer_id: str, order_id: str) -> dict:
    """Get one of a customer's orders: items, prices, promised and delivered times, packing check."""
    return _own(customer_id, order_id)


if __name__ == "__main__":
    mcp.run()
