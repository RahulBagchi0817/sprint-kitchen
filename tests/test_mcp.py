"""The agent finds its tools on the MCP servers, and identity still comes from the sign-in."""

import os

from sprint_kitchen.agent.tools import Connections


async def test_the_agent_discovers_tools_from_all_five_servers(connections):
    names = {s["name"] for s in connections.for_customer("C-002").schemas}
    assert names == {"get_my_orders", "get_order", "get_profile", "get_tracking", "search_policy",
                     "request_payout", "hand_over"}  # Payments is harness-only: no pay tool for the model


async def test_the_model_never_sees_or_sets_the_customer_id(connections):
    tools = connections.for_customer("C-005")  # Marcus
    assert all("customer_id" not in s["input_schema"].get("properties", {}) for s in tools.schemas)
    result, failed, _ = await tools.call("get_order", {"order_id": "SK-1042", "customer_id": "C-001"})
    assert failed and "No order SK-1042" in result  # Priya's order stays Priya's


async def test_tracking_only_for_your_own_orders(connections):
    result, failed, _ = await connections.for_customer("C-005").call("get_tracking", {"order_id": "SK-1070"})
    assert failed


async def test_the_servers_also_run_as_real_processes_over_stdio():
    async with Connections() as real:
        result, failed, _ = await real.for_customer("C-002").call("get_order", {"order_id": "SK-1051"})
    assert not failed and "45 minutes late" in result
    assert os.environ["SK_DATA_DIR"]  # the servers were pointed at this test's world
