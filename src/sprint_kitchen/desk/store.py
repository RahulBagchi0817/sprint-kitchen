"""The support desk's own data: conversations and the email outbox."""

import json

from sprint_kitchen.config import now
from sprint_kitchen.systems._db import connect

SCHEMA = """
CREATE TABLE conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    started_at TEXT NOT NULL,
    scenario TEXT,                    -- set when replaying a recorded scenario in demo mode
    turn INTEGER NOT NULL DEFAULT 0   -- how many scenario lines have been played
);
CREATE TABLE messages (
    conversation_id INTEGER NOT NULL REFERENCES conversations(id),
    seq INTEGER NOT NULL,
    role TEXT NOT NULL,      -- user or assistant, exactly as sent to the model
    content TEXT NOT NULL    -- JSON: a string or a list of content blocks
);
CREATE TABLE outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    to_address TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    sent_at TEXT NOT NULL
);
"""


def start_conversation(customer_id: str, scenario: str | None = None) -> int:
    with connect("desk") as conn:
        cur = conn.execute("INSERT INTO conversations (customer_id, started_at, scenario) VALUES (?, ?, ?)",
                           (customer_id, now().isoformat(timespec="minutes"), scenario))
        return cur.lastrowid


def advance(conversation_id: int) -> None:
    with connect("desk") as conn:
        conn.execute("UPDATE conversations SET turn = turn + 1 WHERE id = ?", (conversation_id,))


def conversation(conversation_id: int) -> dict:
    with connect("desk") as conn:
        return dict(conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone())


def messages(conversation_id: int) -> list[dict]:
    with connect("desk") as conn:
        rows = conn.execute("SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY seq",
                            (conversation_id,))
        return [{"role": r["role"], "content": json.loads(r["content"])} for r in rows]


def save_messages(conversation_id: int, all_messages: list[dict]) -> None:
    """Replace the stored history with the loop's full message list."""
    with connect("desk") as conn:
        conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
        conn.executemany(
            "INSERT INTO messages VALUES (?, ?, ?, ?)",
            [(conversation_id, i, m["role"], json.dumps(m["content"])) for i, m in enumerate(all_messages)],
        )


def send_email(to_address: str, subject: str, body: str) -> None:
    """Sprint Kitchen never sends real email. It lands here, where you can see it."""
    with connect("desk") as conn:
        conn.execute("INSERT INTO outbox (to_address, subject, body, sent_at) VALUES (?, ?, ?, ?)",
                     (to_address, subject, body, now().isoformat(timespec="minutes")))


def outbox() -> list[dict]:
    with connect("desk") as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM outbox ORDER BY id DESC")]
