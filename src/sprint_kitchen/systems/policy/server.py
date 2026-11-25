"""The Policy system as an MCP server. Same pattern as orders/server.py."""

from mcp.server.mcpserver import MCPServer

from sprint_kitchen.systems.policy import data

mcp = MCPServer("sprint-kitchen-policy")


@mcp.tool()
def search_policy(query: str) -> dict:
    """Search Sprint Kitchen's policies (refunds, tone, escalation, account security) by keywords."""
    return {"sections": data.search(query)}


if __name__ == "__main__":
    mcp.run()
