import pytest

from sprint_kitchen import config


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


class FakeModel:
    """A model that says exactly what the test tells it to, in order."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    async def respond(self, system, messages, tools):
        self.calls.append([dict(m) for m in messages])
        return self.replies.pop(0) if self.replies else tool_call("get_my_orders", {})


def tool_call(name, args, call_id="call_1"):
    return {"content": [{"type": "tool_use", "id": call_id, "name": name, "input": args}], "stop_reason": "tool_use"}


def answer(text):
    return {"content": [{"type": "text", "text": text}], "stop_reason": "end_turn"}
