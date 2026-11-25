"""Each system owns its own SQLite file. This only opens them; it never joins across them."""

import sqlite3
from pathlib import Path

from sprint_kitchen.config import settings


def path(system: str) -> Path:
    return settings().data_dir / f"{system}.db"


def connect(system: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path(system))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create(system: str, schema: str) -> sqlite3.Connection:
    """Start a system's database from empty."""
    p = path(system)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.unlink(missing_ok=True)
    conn = connect(system)
    conn.executescript(schema)
    return conn


def pounds(pence: int) -> str:
    return f"£{pence / 100:.2f}"
