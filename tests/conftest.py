import inspect

import pytest

from sprint_kitchen import config


def pytest_collection_modifyitems(items):
    """Run every async test with anyio, so MCP connections open and close in the same task."""
    for item in items:
        if inspect.iscoroutinefunction(getattr(item, "function", None)):
            item.add_marker(pytest.mark.anyio)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def world(tmp_path, monkeypatch):
    """Every test gets its own fresh world in a temporary folder, in demo mode."""
    monkeypatch.setenv("SK_DATA_DIR", str(tmp_path / "world"))
    monkeypatch.setenv("SK_MODE", "demo")
    config.settings.cache_clear()
    from sprint_kitchen.seed.build import reset_world

    reset_world()
    yield
    config.settings.cache_clear()


@pytest.fixture
async def connections():
    """The five MCP servers, run inside the test process so they see the test's world."""
    from sprint_kitchen.agent.tools import Connections

    async with Connections(in_process=True) as c:
        yield c


class FakeModel:
    """A model that says exactly what the test tells it to, in order."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []
        self.tool_choices = []

    async def respond(self, system, messages, tools, tool_choice=None):
        self.calls.append([dict(m) for m in messages])
        self.tool_choices.append(tool_choice)
        return self.replies.pop(0) if self.replies else tool_call("get_my_orders", {})


def tool_call(name, args, call_id="call_1"):
    return {"content": [{"type": "tool_use", "id": call_id, "name": name, "input": args}], "stop_reason": "tool_use"}


def answer(text):
    return {"content": [{"type": "text", "text": text}], "stop_reason": "end_turn"}
