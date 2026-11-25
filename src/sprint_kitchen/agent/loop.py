"""The agent loop.

An AI agent is a model in a loop: send it the conversation and the tools it may use, run any
tool it asks for, give it the result, and go round again until it answers in words.
"""

from collections.abc import Callable

from sprint_kitchen.agent.tools import Toolbox
from sprint_kitchen.model import Model

GAVE_UP = "Sorry, I couldn't sort that out. A person from our team will pick this up."


def text_of(reply: dict) -> str:
    return "\n".join(block["text"] for block in reply["content"] if block["type"] == "text").strip()


async def run_agent(messages: list[dict], *, model: Model, tools: Toolbox, system: str, max_turns: int,
                    view: Callable[[list[dict]], list[dict]] = lambda m: m) -> str:
    """Run until the model answers or max_turns is reached. Appends everything to `messages`."""
    for _ in range(max_turns):
        # 1. Ask the model what to do next.
        reply = await model.respond(system, view(messages), tools.schemas)
        messages.append({"role": "assistant", "content": reply["content"]})

        # 2. No tool requested? Then this is the answer.
        if reply["stop_reason"] != "tool_use":
            return text_of(reply)

        # 3. Run every tool it asked for and hand back the results.
        results = []
        for block in reply["content"]:
            if block["type"] == "tool_use":
                output, failed = await tools.call(block["name"], block["input"])
                results.append({"type": "tool_result", "tool_use_id": block["id"], "content": output,
                                "is_error": failed})
        messages.append({"role": "user", "content": results})

    # 4. A loop must always end. Never let a model spin (and spend) forever.
    messages.append({"role": "assistant", "content": [{"type": "text", "text": GAVE_UP}]})
    return GAVE_UP
