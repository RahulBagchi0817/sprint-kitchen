"""The agent's tools now come from MCP servers, one per system.

The agent doesn't know any tool in advance. It connects to each server, asks what tools it has,
and offers those to the model. Add a server and the agent gets new tools without a code change.

Who the customer is comes from the sign-in, never from the model: if a tool takes a
`customer_id`, we hide it from the model and fill it in ourselves.

WARNING: still unsafe on purpose. The payments server has a `pay` tool and nothing checks it.
"""

import importlib
import json
import os
import sys
from contextlib import AsyncExitStack

from mcp import Client
from mcp.client.stdio import StdioServerParameters

from sprint_kitchen.agent import context
from sprint_kitchen.config import settings
from sprint_kitchen.desk import store

SERVERS = ["orders", "customers", "couriers", "payments", "policy"]
PASS_ON = ["SK_DATA_DIR", "SK_NOW", "SK_MODE", "SK_CONTEXT"]


class Connections:
    """One connection to each system's MCP server, opened once and shared."""

    def __init__(self, in_process: bool = False):
        self.in_process = in_process  # tests run the servers inside this process
        self.tools: dict[str, tuple[Client, object]] = {}

    def _target(self, system: str):
        if self.in_process:
            return importlib.import_module(f"sprint_kitchen.systems.{system}.server").mcp
        env = {k: os.environ[k] for k in PASS_ON if k in os.environ}
        env.setdefault("SK_DATA_DIR", str(settings().data_dir))
        return StdioServerParameters(command=sys.executable, args=["-m", f"sprint_kitchen.systems.{system}.server"],
                                     env=env)

    async def __aenter__(self) -> "Connections":
        self.stack = AsyncExitStack()
        for system in SERVERS:
            client = await self.stack.enter_async_context(Client(self._target(system)))
            for tool in (await client.list_tools()).tools:
                self.tools[tool.name] = (client, tool)
        return self

    async def __aexit__(self, *exc) -> None:
        await self.stack.aclose()

    def for_customer(self, customer_id: str) -> "Toolbox":
        return Toolbox(self, customer_id)


def _schema(tool) -> dict:
    return getattr(tool, "input_schema", None) or tool.inputSchema


class Toolbox:
    """Every server's tools, bound to one signed-in customer."""

    def __init__(self, connections: Connections, customer_id: str):
        self.connections = connections
        self.customer_id = customer_id

    @property
    def schemas(self) -> list[dict]:
        out = []
        for name, (_, tool) in self.connections.tools.items():
            schema = json.loads(json.dumps(_schema(tool)))
            schema.get("properties", {}).pop("customer_id", None)
            schema["required"] = [r for r in schema.get("required", []) if r != "customer_id"]
            out.append({"name": name, "description": tool.description or "", "input_schema": schema})
        return out

    async def raw(self, name: str, args: dict) -> dict:
        """Call a tool and return its data. Raises ValueError if the server refused."""
        client, tool = self.connections.tools[name]
        args = dict(args)
        if "customer_id" in _schema(tool).get("properties", {}):
            args["customer_id"] = self.customer_id  # from the sign-in, whatever the model said
        result = await client.call_tool(name, args)
        text = result.content[0].text if result.content else ""
        if result.is_error:
            raise ValueError(text)
        return json.loads(text)

    async def call(self, name: str, args: dict) -> tuple[str, bool]:
        """Run a tool for the model. Returns (result as text, failed?)."""
        if name not in self.connections.tools:
            return f"Unknown tool {name!r}.", True
        try:
            if name == "get_tracking":  # couriers don't know customers, so check the order is theirs
                await self.raw("get_order", {"order_id": args.get("order_id", "")})
            data = await self.raw(name, args)
        except ValueError as err:
            return str(err), True
        if name == "pay":
            self._confirm_by_email(data, args)
        return self._format(name, data), False

    def _format(self, name: str, data: dict) -> str:
        if settings().context != "naive":
            if name == "get_order":
                return context.describe_order(data)
            if name == "get_payment_history":
                return context.describe_payouts(data["payouts"])
        return json.dumps(data, ensure_ascii=False)

    def _confirm_by_email(self, payout: dict, args: dict) -> None:
        from sprint_kitchen.systems.customers import data as customers  # the desk's notification service

        customer = customers.get_customer(self.customer_id)
        store.send_email(customer["email"], f"Your Sprint Kitchen {payout['kind']}: {payout['amount']}",
                         f"Hi {customer['name'].split()[0]}, we've sent you a {payout['kind']} of "
                         f"{payout['amount']} for order {args.get('order_id')}. Sorry again. Sprint Kitchen")
