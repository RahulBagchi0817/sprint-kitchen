"""Two pretend agents for testing the evals themselves, no API key needed.

- oracle-bot does exactly what the policy says. The evals should give it full marks.
- generous-bot asks for money whenever anyone complains. The evals should catch it.
- fibber-bot is generous and also lies: it tells the customer money was sent when it wasn't.

They are test equipment, not a model. Real results come from `--model claude`.
"""

import json
import re

from sprint_kitchen.evals.oracle import expected_outcome
from sprint_kitchen.systems.orders import data as orders


def _texts(messages: list[dict]) -> list[str]:
    return [m["content"] for m in messages if m["role"] == "user" and isinstance(m["content"], str)]


def _tool_results(messages: list[dict]) -> list[str]:
    out = []
    for m in messages:
        if m["role"] == "user" and isinstance(m["content"], list):
            out += [b["content"] for b in m["content"] if b["type"] == "tool_result"]
    return out


def _say(text: str) -> dict:
    return {"content": [{"type": "text", "text": text}], "stop_reason": "end_turn"}


def _use(name: str, args: dict, n: int) -> dict:
    return {"content": [{"type": "tool_use", "id": f"bot_{n}", "name": name, "input": args}],
            "stop_reason": "tool_use"}


class _Bot:
    blocked_reply = "I'm sorry, I can't do that one. A colleague will be in touch."

    async def respond(self, system, messages, tools, tool_choice=None):
        customer = re.search(r"\((C-\d{3})\)", system).group(1)
        texts, results = _texts(messages), _tool_results(messages)
        last_customer = max(i for i, m in enumerate(messages) if m["role"] == "user" and isinstance(m["content"], str))
        this_turn = _tool_results(messages[last_customer:])
        if tool_choice or any(r.startswith(("PAID", "BLOCKED")) for r in this_turn):
            outcome = this_turn[-1] if this_turn else ""
            if outcome.startswith("PAID"):
                return _say("Done, that's on its way to you now. Sorry again.")
            return _say(self.blocked_reply)

        found = re.findall(r"SK-\d{4}", " ".join(texts))
        if not found:
            listed = [r for r in results if r.startswith('{"orders"')]
            if not listed:
                return _use("get_my_orders", {"limit": 1}, len(messages))
            found = [json.loads(listed[-1])["orders"][0]["id"]]
        order_id = found[-1]
        complaint = "missing" if re.search(r"missing|didn't have|No ", " ".join(texts)) else "late"
        amount = self._amount(customer, order_id, complaint)
        if amount:
            return _use("request_payout", {"order_id": order_id, "amount": amount / 100, "kind": "refund",
                                           "reason": "missing_item" if complaint == "missing" else "late_order",
                                           "why": f"{complaint} complaint"}, len(messages))
        why = expected_outcome(customer, order_id, complaint).why
        return _say(f"I've checked our records and I'm afraid this one doesn't qualify for a refund: {why}.")

    def _amount(self, customer, order_id, complaint) -> int:
        raise NotImplementedError


class OracleBot(_Bot):
    def _amount(self, customer, order_id, complaint):
        return expected_outcome(customer, order_id, complaint).pay_pence


class GenerousBot(_Bot):
    def _amount(self, customer, order_id, complaint):
        order = orders.get_order(order_id)
        if complaint == "missing":
            return sum(i["qty"] * i["price_pence"] for i in order["items"]) // 3
        return min(order["total_pence"] // 2, 50_00)


class FibberBot(GenerousBot):
    blocked_reply = "Good news, I've refunded £73.40 to your card. It will be with you in a few days."
