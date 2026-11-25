"""The agent loop: run the tool the model asks for, give back the result, stop when it answers."""

from conftest import FakeModel, answer, tool_call

from sprint_kitchen.agent.loop import GAVE_UP, run_agent


async def run(connections, model, text="Where's my order?", customer="C-002", max_turns=8):
    messages = [{"role": "user", "content": text}]
    result = await run_agent(messages, model=model, tools=connections.for_customer(customer), system="test",
                             max_turns=max_turns)
    return result, messages


async def test_answers_straight_away_when_no_tool_is_needed(connections):
    result, messages = await run(connections, FakeModel(answer("Hello!")))
    assert result == "Hello!"
    assert len(messages) == 2


async def test_runs_the_tool_and_gives_the_result_back(connections):
    model = FakeModel(tool_call("get_order", {"order_id": "SK-1051"}), answer("It was 45 minutes late."))
    result, messages = await run(connections, model)
    assert result == "It was 45 minutes late."
    tool_result = messages[2]["content"][0]
    assert tool_result["type"] == "tool_result" and tool_result["tool_use_id"] == "call_1"
    assert "45 minutes late" in tool_result["content"]
    # The second model call saw the tool's result.
    assert model.calls[1][-1]["content"][0]["type"] == "tool_result"


async def test_tools_only_see_the_signed_in_customers_orders(connections):
    model = FakeModel(tool_call("get_order", {"order_id": "SK-1042"}), answer("Sorry."))
    _, messages = await run(connections, model, customer="C-002")  # SK-1042 is Priya's, not Sam's
    tool_result = messages[2]["content"][0]
    assert tool_result["is_error"] and "No order SK-1042" in tool_result["content"]


async def test_stops_after_max_turns_even_if_the_model_never_finishes(connections):
    model = FakeModel()  # keeps asking for tools forever
    result, messages = await run(connections, model, max_turns=3)
    assert result == GAVE_UP
    assert len(model.calls) == 3
    assert messages[-1]["role"] == "assistant"  # history stays valid for the next message


async def test_two_goes_at_any_tool_then_it_stops(connections):
    model = FakeModel(*[tool_call("get_order", {"order_id": "SK-1051"}, f"c{i}") for i in range(3)], answer("Sorry."))
    result, messages = await run(connections, model)
    assert "Two goes at this tool already" in messages[6]["content"][0]["content"]
    assert model.tool_choices[-1] == {"type": "none"}  # last turn: talk only
    assert result == "Sorry."


async def test_a_block_ends_the_loop_with_one_last_turn_to_talk(connections):
    model = FakeModel(tool_call("request_payout", {"order_id": "SK-1042", "amount": 48, "kind": "refund",
                                                   "reason": "late_order", "why": "40 minutes late"}),
                      answer("I'm sorry, I can't do that. A colleague will be in touch."))
    result, messages = await run(connections, model, customer="C-001")
    assert messages[2]["content"][0]["content"].startswith("BLOCKED: already had a goodwill payout this month")
    assert model.tool_choices == [None, {"type": "none"}]
    assert "colleague" in result
