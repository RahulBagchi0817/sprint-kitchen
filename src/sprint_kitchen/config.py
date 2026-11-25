"""Settings from sprint_kitchen.toml, plus the app's fixed clock."""

import os
import tomllib
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    now: datetime
    seed: int
    data_dir: Path
    mode: str  # "live" or "demo", after resolving "auto"
    model: str
    max_tokens: int
    max_turns: int
    context: str


@lru_cache
def settings() -> Settings:
    load_dotenv(ROOT / ".env")
    raw = tomllib.loads((ROOT / "sprint_kitchen.toml").read_text())
    world, agent = raw["world"], raw["agent"]
    mode = os.environ.get("SK_MODE", agent["mode"])
    if mode == "auto":
        mode = "live" if os.environ.get("ANTHROPIC_API_KEY") else "demo"
    data_dir = Path(os.environ.get("SK_DATA_DIR", world["data_dir"]))
    return Settings(
        now=datetime.fromisoformat(os.environ.get("SK_NOW", world["now"])),
        seed=int(world["seed"]),
        data_dir=data_dir if data_dir.is_absolute() else ROOT / data_dir,
        mode=mode,
        model=agent["model"],
        max_tokens=int(agent["max_tokens"]),
        max_turns=int(agent["max_turns"]),
        context=os.environ.get("SK_CONTEXT", agent["context"]),
    )


def now() -> datetime:
    """The time inside Sprint Kitchen. Never use datetime.now() for business logic."""
    return settings().now
