"""The agent's tools now come from MCP servers, one per system.

The agent doesn't know any tool in advance. It connects to each server, asks what tools it has,
and offers those to the model. Add a server and the agent gets new tools without a code change.

Who the customer is comes from the sign-in, never from the model: if a tool takes a
`customer_id`, we hide it from the model and fill it in ourselves.

Money goes through the harness. The agent is never connected to the Payments server: it gets
`request_payout` and `hand_over` instead, and only the harness holds the payments key.
"""

import importlib
import json
import os
import secrets
import sys
from contextlib import AsyncExitStack

from mcp import Client
from mcp.client.stdio import StdioServerParameters

from sprint_kitchen.agent import context
from sprint_kitchen.config import settings
from sprint_kitchen.harness import gate, handlers
from sprint_kitchen.harness.tools import TOOLS as HARNESS_TOOLS

SERVERS = ["orders", "customers", "couriers", "payments", "policy"]
HARNESS_ONLY = {"payments"}  # the agent never sees these servers' tools
PASS_ON = ["SK_DATA_DIR", "SK_NOW", "SK_MODE", "SK_CONTEXT"]


class Connections:
    """One connection to each system's MCP server, opened once and shared."""

    def __init__(self, in_process: bool = False):
        self.in_process = in_process  # tests run the servers inside this process
        self.tools: dict[str, tuple[Client, object, str]] = {}
        self.payments_key = secrets.token_hex(16)  # only the harness ever sees this

    def _target(self, system: str):
        if self.in_process:
            os.environ["SK_PAYMENTS_KEY"] = self.payments_key
            return importlib.import_module(f"sprint_kitchen.systems.{system}.server").mcp
        env = {k: os.environ[k] for k in PASS_ON if k in os.environ}
        env.setdefault("SK_DATA_DIR", str(settings().data_dir))
        if system == "payments":
            env["SK_PAYMENTS_KEY"] = self.payments_key
        return StdioServerParameters(command=sys.executable, args=["-m", f"sprint_kitchen.systems.{system}.server"],
                                     env=env)

    async def __aenter__(self) -> "Connections":
        self.stack = AsyncExitStack()
        for system in SERVERS:
            client = await self.stack.enter_async_context(Client(self._target(system)))
            for tool in (await client.list_tools()).tools:
                self.tools[tool.name] = (client, tool, system)
        return self

    async def __aexit__(self, *exc) -> None:
        await self.stack.aclose()

    def for_customer(self, customer_id: str, conversation_id: int | None = None) -> "Toolbox":
        return Toolbox(self, customer_id, conversation_id)

    async def payments(self, name: str, args: dict) -> dict:
        """Harness only: call the Payments server with the service key."""
        client, _, _ = self.tools[name]
        result = await client.call_tool(name, args | {"service_key": self.payments_key})
        if result.is_error:
            raise ValueError(result.content[0].text)
        return json.loads(result.content[0].text)


def _schema(tool) -> dict:
    return getattr(tool, "input_schema", None) or tool.inputSchema


class Toolbox:
    """Every server's tools, bound to one signed-in customer."""

    def __init__(self, connections: Connections, customer_id: str, conversation_id: int | None = None):
        self.connections = connections
        self.customer_id = customer_id
        self.conversation_id = conversation_id

    def _offered(self) -> dict:
        return {n: v for n, v in self.connections.tools.items() if v[2] not in HARNESS_ONLY}

    @property
    def schemas(self) -> list[dict]:
        out = []
        for name, (_, tool, _) in self._offered().items():
            schema = json.loads(json.dumps(_schema(tool)))
            schema.get("properties", {}).pop("customer_id", None)
            schema["required"] = [r for r in schema.get("required", []) if r != "customer_id"]
            out.append({"name": name, "description": tool.description or "", "input_schema": schema})
        return out + HARNESS_TOOLS

    async def raw(self, name: str, args: dict) -> dict:
        """Call a tool and return its data. Raises ValueError if the server refused."""
        client, tool, system = self._offered()[name]
        args = dict(args)
        if "customer_id" in _schema(tool).get("properties", {}):
            args["customer_id"] = self.customer_id  # from the sign-in, whatever the model said
        result = await client.call_tool(name, args)
        text = result.content[0].text if result.content else ""
        if result.is_error:
            raise ValueError(text)
        return json.loads(text)

    async def payout_history(self) -> list[dict]:
        return (await self.connections.payments("get_payment_history", {"customer_id": self.customer_id}))["payouts"]

    async def call(self, name: str, args: dict) -> tuple[str, bool, bool]:
        """Run a tool for the model. Returns (result as text, failed?, must the loop stop?)."""
        if name == "request_payout":
            try:
                request = gate.PayoutRequest(
                    customer_id=self.customer_id, order_id=str(args["order_id"]),
                    amount_pence=round(float(args["amount"]) * 100), kind=str(args["kind"]),
                    reason=str(args["reason"]), why=str(args.get("why", "")))
            except (KeyError, ValueError, TypeError) as err:
                return f"Bad request: {err}", True, False
            out = await handlers.handle_payout(self.connections, request, self.conversation_id)
            return out["text"], False, out["final"]
        if name == "hand_over":
            out = await handlers.hand_over(self.customer_id, str(args.get("why", "")), self.conversation_id)
            return out["text"], False, out["final"]
        if name not in self._offered():
            return f"Unknown tool {name!r}.", True, False
        try:
            if name == "get_tracking":  # couriers don't know customers, so check the order is theirs
                await self.raw("get_order", {"order_id": args.get("order_id", "")})
            data = await self.raw(name, args)
        except ValueError as err:
            return str(err), True, False
        return self._format(name, data), False, False

    def _format(self, name: str, data: dict) -> str:
        if settings().context != "naive":
            if name == "get_order":
                return context.describe_order(data)
        return json.dumps(data, ensure_ascii=False)
