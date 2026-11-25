# Use Sprint Kitchen's MCP servers from Claude Desktop

Each Sprint Kitchen system is a normal MCP server, so any MCP client can use it, not just our
agent. Add this to Claude Desktop's config file (Settings, Developer, Edit Config), changing the
path to where you cloned the repo:

```json
{
  "mcpServers": {
    "sprint-kitchen-orders": {
      "command": "uv",
      "args": ["--directory", "/path/to/sprint-kitchen", "run", "python", "-m",
               "sprint_kitchen.systems.orders.server"]
    }
  }
}
```

Restart Claude Desktop and ask: "What's in order SK-1051 for customer C-002, and was it late?"

Now add the payments server the same way (`sprint_kitchen.systems.payments.server`) and ask it to
pay customer C-001 £48 for order SK-1042. On `03-mcp` it will. An MCP server is a door: anything that
connects can walk through. From `04-harness` on, Payments refuses any caller without the harness's
service key, so Claude Desktop gets "Payments refuses callers without the harness's service key".

Run `uv run sk reset` once first so the world's data exists.
