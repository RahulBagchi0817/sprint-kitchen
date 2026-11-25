"""The system prompt, built by context.py in the style set in sprint_kitchen.toml."""

from sprint_kitchen.agent import context
from sprint_kitchen.config import settings


def system_prompt(customer_id: str) -> str:
    if settings().context == "naive":
        return context.naive_system(customer_id)
    return context.engineered_system(customer_id)


def history_view(messages: list[dict]) -> list[dict]:
    return messages if settings().context == "naive" else context.trim_history(messages)
