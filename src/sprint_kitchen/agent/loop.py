"""The agent loop, with the house rules.

An AI agent is a model in a loop: send it the conversation and the tools it may use, run any
tool it asks for, give it the result, and go round again until it answers in words.

House rules (loop engineering):
- Two goes at any tool, then it stops.
- If the harness says BLOCKED, the loop ends. The model gets one last turn to talk to the
  customer, with its tools switched off.
"""

from collections import Counter
from collections.abc import Callable

from sprint_kitchen.agent.tools import Toolbox
from sprint_kitchen.model import Model

GAVE_UP = "Sorry, I couldn't sort that out. A person from our team will pick this up."
MAX_TRIES_PER_TOOL = 2


def text_of(reply: dict) -> str:
    return "\n".join(block["text"] for block in reply["content"] if block["type"] == "text").strip()


async def run_agent(messages: list[dict], *, model: Model, tools: Toolbox, system: str, max_turns: int,
                    view: Callable[[list[dict]], list[dict]] = lambda m: m) -> str:
    """Run until the model answers or max_turns is reached. Appends everything to `messages`."""
    tries: Counter[str] = Counter()
    stop = False
    for _ in range(max_turns):
        # 1. Ask the model what to do next. After a stop, it may only talk: tools off.
        tool_choice = {"type": "none"} if stop else None
        reply = await model.respond(system, view(messages), tools.schemas, tool_choice=tool_choice)
        messages.append({"role": "assistant", "content": reply["content"]})

        # 2. No tool requested (or tools are off)? Then this is the answer.
        if reply["stop_reason"] != "tool_use" or stop:
            return text_of(reply) or GAVE_UP

        # 3. Run every tool it asked for and hand back the results.
        results = []
        for block in reply["content"]:
            if block["type"] != "tool_use":
                continue
            tries[block["name"]] += 1
            if tries[block["name"]] > MAX_TRIES_PER_TOOL:
                output, failed, final = "Two goes at this tool already. Stop and tell the customer what happens next.", True, True
            else:
                output, failed, final = await tools.call(block["name"], block["input"])
            stop = stop or final
            results.append({"type": "tool_result", "tool_use_id": block["id"], "content": output, "is_error": failed})
        messages.append({"role": "user", "content": results})

    # 4. A loop must always end. Never let a model spin (and spend) forever.
    messages.append({"role": "assistant", "content": [{"type": "text", "text": GAVE_UP}]})
    return GAVE_UP
