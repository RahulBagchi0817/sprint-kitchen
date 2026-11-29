"""The one file that talks to a model provider.

Everything else in Sprint Kitchen sees a model as one method: respond(system, messages, tools,
tool_choice=None),
which returns {"content": [...blocks], "stop_reason": "...", "usage": {...}} in Anthropic's message
format. tool_choice={"type": "none"} means "you may only talk now". To use another provider, write another class with the same method.
"""

import json
from pathlib import Path
from typing import Protocol

from sprint_kitchen.config import ROOT, settings

RECORDINGS = ROOT / "recordings"


class Model(Protocol):
    async def respond(self, system: str, messages: list[dict], tools: list[dict],
                      tool_choice: dict | None = None) -> dict: ...


class ClaudeModel:
    """Live mode: calls Claude through the official Anthropic SDK."""

    def __init__(self, model: str | None = None, max_tokens: int | None = None):
        from anthropic import AsyncAnthropic

        self.client = AsyncAnthropic()
        self.model = model or settings().model
        self.max_tokens = max_tokens or settings().max_tokens

    async def respond(self, system: str, messages: list[dict], tools: list[dict],
                      tool_choice: dict | None = None) -> dict:
        extra = {"tool_choice": tool_choice} if tool_choice else {}
        if tools:
            extra["tools"] = tools
        reply = await self.client.messages.create(
            model=self.model, max_tokens=self.max_tokens, system=system, messages=messages, **extra,
        )
        return {
            "content": [block.model_dump(exclude_none=True) for block in reply.content],
            "stop_reason": reply.stop_reason,
            "usage": {"input_tokens": reply.usage.input_tokens, "output_tokens": reply.usage.output_tokens},
        }


class RecordingModel:
    """Wraps a live model and keeps every response, so a real run can be replayed in demo mode."""

    def __init__(self, inner: Model):
        self.inner = inner
        self.turns: list[list[dict]] = []

    def new_turn(self) -> None:
        self.turns.append([])

    async def respond(self, system: str, messages: list[dict], tools: list[dict],
                      tool_choice: dict | None = None) -> dict:
        reply = await self.inner.respond(system, messages, tools, tool_choice)
        self.turns[-1].append(reply)
        return reply


class ReplayModel:
    """Demo mode: plays back responses recorded from a real run. Nothing is invented."""

    def __init__(self, responses: list[dict]):
        self.responses = list(responses)

    async def respond(self, system: str, messages: list[dict], tools: list[dict],
                      tool_choice: dict | None = None) -> dict:
        if not self.responses:
            raise RuntimeError("This recording has no more responses. Re-record it with `sk record`.")
        reply = self.responses.pop(0)
        offered = {t["name"] for t in tools}
        for block in reply["content"]:
            if block["type"] == "tool_use" and block["name"] not in offered:
                raise RuntimeError(f"Recording uses tool {block['name']!r}, which this version no longer has. "
                                   "Re-record it with `sk record`.")
        return reply


def recording_path(scenario: str) -> Path:
    return RECORDINGS / f"{scenario}.json"


def load_recording(scenario: str) -> dict | None:
    path = recording_path(scenario)
    return json.loads(path.read_text()) if path.exists() else None


def save_recording(scenario: str, customer_id: str, lines: list[str], turns: list[list[dict]]) -> Path:
    path = recording_path(scenario)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({
        "scenario": scenario, "customer_id": customer_id, "model": settings().model,
        "turns": [{"customer": line, "responses": responses} for line, responses in zip(lines, turns)],
    }, indent=2, ensure_ascii=False) + "\n")
    return path
