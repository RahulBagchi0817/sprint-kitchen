"""The Customers system as an MCP server. Same pattern as orders/server.py."""

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from sprint_kitchen.systems.customers import data

mcp = MCPServer("sprint-kitchen-customers")


@mcp.tool()
def get_profile(customer_id: str) -> dict:
    """Get a customer's profile: name and when they joined. Contact details are not shared."""
    customer = data.get_customer(customer_id)
    if not customer:
        raise ToolError(f"No customer {customer_id}.")
    return {"id": customer["id"], "name": customer["name"], "joined": customer["joined"]}


if __name__ == "__main__":
    mcp.run()
