"""One customer message in, one agent answer out. Used by the web desk and the `sk` commands."""

from sprint_kitchen.agent.loop import run_agent
from sprint_kitchen.agent.prompt import history_view, system_prompt
from sprint_kitchen.agent.tools import Connections
from sprint_kitchen.config import settings
from sprint_kitchen.desk import store
from sprint_kitchen.model import ClaudeModel, Model, ReplayModel, load_recording


async def send(connections: Connections, conversation_id: int, text: str, model: Model) -> str:
    conversation = store.conversation(conversation_id)
    tools = connections.for_customer(conversation["customer_id"], conversation_id)
    messages = store.messages(conversation_id)
    messages.append({"role": "user", "content": text})
    answer = await run_agent(messages, model=model, tools=tools, system=await system_prompt(tools),
                             max_turns=settings().max_turns, view=history_view)
    store.save_messages(conversation_id, messages)
    return answer


async def send_live(connections: Connections, conversation_id: int, text: str) -> str:
    return await send(connections, conversation_id, text, ClaudeModel())


def next_line(conversation_id: int) -> str | None:
    """The next scripted customer line in a demo scenario, if there is one."""
    conversation = store.conversation(conversation_id)
    recording = load_recording(conversation["scenario"]) if conversation["scenario"] else None
    if not recording or conversation["turn"] >= len(recording["turns"]):
        return None
    return recording["turns"][conversation["turn"]]["customer"]


async def play_next(connections: Connections, conversation_id: int) -> str | None:
    """Demo mode: send the next scripted line and replay the model's recorded answer."""
    conversation = store.conversation(conversation_id)
    recording = load_recording(conversation["scenario"])
    if not recording or conversation["turn"] >= len(recording["turns"]):
        return None
    turn = recording["turns"][conversation["turn"]]
    answer = await send(connections, conversation_id, turn["customer"], ReplayModel(turn["responses"]))
    store.advance(conversation_id)
    return answer
