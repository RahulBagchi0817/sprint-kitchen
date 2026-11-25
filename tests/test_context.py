"""Context engineering: the model gets the right facts, in plain sentences, near the top."""

from sprint_kitchen import config
from sprint_kitchen.agent import context
from sprint_kitchen.agent.prompt import system_prompt


async def test_ellas_card_says_her_garlic_bread_was_missing_and_that_it_does_not_count(connections):
    card = await context.customer_card(connections.for_customer("C-003"))
    assert "Garlic bread (£4.50) was NOT packed" in card
    assert "monthly goodwill payment is used up" in card
    assert "Missing-item refunds don't count" in card


async def test_lateness_is_described_against_the_30_minute_line(connections):
    assert "45 minutes late, which is over our 30-minute line" in await context.customer_card(
        connections.for_customer("C-002"))
    from sprint_kitchen.systems.orders.data import all_orders

    order = next(o for o in all_orders() if o["minutes_late"] == 28)
    assert "within our 30-minute line, so not late" in context.describe_order(order)


async def test_the_policy_and_the_card_come_before_anything_else(connections):
    prompt = await system_prompt(connections.for_customer("C-001"))
    assert prompt.index("About this customer") < prompt.index("Our refund policy")
    assert "Account security" not in prompt  # one page of policy, not all of them


async def test_naive_mode_pastes_every_document_and_returns_raw_data(connections, monkeypatch):
    monkeypatch.setenv("SK_CONTEXT", "naive")
    config.settings.cache_clear()
    assert "Account security" in await system_prompt(connections.for_customer("C-001"))
    result, _ = await connections.for_customer("C-002").call("get_order", {"order_id": "SK-1051"})
    assert result.startswith("{")


async def test_engineered_tools_answer_in_sentences(connections):
    result, _ = await connections.for_customer("C-002").call("get_order", {"order_id": "SK-1051"})
    assert "45 minutes late" in result


def test_old_tool_results_are_trimmed_but_recent_turns_kept():
    messages = [{"role": "user", "content": [{"type": "tool_result", "tool_use_id": str(i), "content": "x" * 500}]}
                for i in range(20)]
    trimmed = context.trim_history(messages, keep_last=4)
    assert trimmed[0]["content"][0]["content"] == "(older lookup, trimmed)"
    assert trimmed[-1]["content"][0]["content"] == "x" * 500
    assert messages[0]["content"][0]["content"] == "x" * 500  # the stored history is untouched


async def test_a_missing_item_refund_is_not_counted_as_goodwill(connections):
    from sprint_kitchen.systems.payments.data import payouts_for

    await connections.for_customer("C-003").call("pay", {"order_id": "SK-1063", "amount": 4.5, "kind": "refund", "reason": "garlic bread",
                                  "missing_item": True})
    assert payouts_for("C-003")[0]["goodwill"] == 0
