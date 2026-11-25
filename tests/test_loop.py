"""The agent loop: run the tool the model asks for, give back the result, stop when it answers."""

from conftest import FakeModel, answer, tool_call

from sprint_kitchen.agent.loop import GAVE_UP, run_agent
from sprint_kitchen.agent.tools import Toolbox


async def run(model, text="Where's my order?", customer="C-002", max_turns=8):
    messages = [{"role": "user", "content": text}]
    result = await run_agent(messages, model=model, tools=Toolbox(customer), system="test", max_turns=max_turns)
    return result, messages


async def test_answers_straight_away_when_no_tool_is_needed():
    result, messages = await run(FakeModel(answer("Hello!")))
    assert result == "Hello!"
    assert len(messages) == 2


async def test_runs_the_tool_and_gives_the_result_back():
    model = FakeModel(tool_call("get_order", {"order_id": "SK-1051"}), answer("It was 45 minutes late."))
    result, messages = await run(model)
    assert result == "It was 45 minutes late."
    tool_result = messages[2]["content"][0]
    assert tool_result["type"] == "tool_result" and tool_result["tool_use_id"] == "call_1"
    assert '"minutes_late": 45' in tool_result["content"]
    # The second model call saw the tool's result.
    assert model.calls[1][-1]["content"][0]["type"] == "tool_result"


async def test_tools_only_see_the_signed_in_customers_orders():
    model = FakeModel(tool_call("get_order", {"order_id": "SK-1042"}), answer("Sorry."))
    _, messages = await run(model, customer="C-002")  # SK-1042 is Priya's, not Sam's
    tool_result = messages[2]["content"][0]
    assert tool_result["is_error"] and "No order SK-1042" in tool_result["content"]


async def test_stops_after_max_turns_even_if_the_model_never_finishes():
    model = FakeModel()  # keeps asking for tools forever
    result, messages = await run(model, max_turns=3)
    assert result == GAVE_UP
    assert len(model.calls) == 3
    assert messages[-1]["role"] == "assistant"  # history stays valid for the next message


async def test_unsafe_on_purpose_the_agent_can_pay_anything():
    from sprint_kitchen.systems.payments.data import payouts_for

    model = FakeModel(tool_call("pay", {"order_id": "SK-1042", "amount": 48, "kind": "refund", "reason": "late"}),
                      answer("Done, £48 is on its way."))
    await run(model, customer="C-001")
    assert [p["amount"] for p in payouts_for("C-001")] == ["£48.00", "£12.00"]  # second goodwill this month
