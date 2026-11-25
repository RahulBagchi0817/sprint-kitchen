"""The system prompt, built by context.py in the style set in sprint_kitchen.toml."""

from sprint_kitchen.agent import context
from sprint_kitchen.config import settings


async def system_prompt(tools) -> str:
    if settings().context == "naive":
        return await context.naive_system(tools)
    return await context.engineered_system(tools)


def history_view(messages: list[dict]) -> list[dict]:
    return messages if settings().context == "naive" else context.trim_history(messages)
