"""The Couriers system as an MCP server. Same pattern as orders/server.py."""

from mcp.server.mcpserver import MCPServer

from sprint_kitchen.systems.couriers import data

mcp = MCPServer("sprint-kitchen-couriers")


@mcp.tool()
def get_tracking(order_id: str) -> dict:
    """Get the courier's delivery timeline for an order, including the courier's own notes."""
    return {"order_id": order_id, "events": data.tracking(order_id)}


if __name__ == "__main__":
    mcp.run()
