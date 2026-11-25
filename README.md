# Sprint Kitchen

A made-up food delivery app with an AI support assistant, built one idea at a time so you can
learn how to build AI agents properly. Every step is a git tag with its own video.

## You are on `03-mcp`: MCP servers in Python

Each Sprint Kitchen system is now its own [MCP](https://modelcontextprotocol.io) server, built
with the official Python SDK. The agent no longer has tools written into it: it connects to the
five servers, asks each what tools it has, and offers those to the model.

- The pattern, in about 40 lines: [`systems/orders/server.py`](src/sprint_kitchen/systems/orders/server.py).
  The other four servers follow it exactly.
- The agent side: [`agent/tools.py`](src/sprint_kitchen/agent/tools.py). If a tool takes a
  `customer_id`, it's hidden from the model and filled in from the sign-in, so the model can't
  ask about someone else.
- The same servers work in Claude Desktop: [docs/claude-desktop.md](docs/claude-desktop.md).

What changed since the last step: [02-context...03-mcp](https://github.com/RahulBagchi0817/sprint-kitchen/compare/02-context...03-mcp)

Video: *How to Build an MCP Server in Python (and Connect It to Claude)* (coming soon)

> **Warning: still unsafe on purpose.** The payments server pays whoever asks. Connect it to
> Claude Desktop and Claude Desktop can send money. Tag `04-harness` locks it.

## Run it

You need [uv](https://docs.astral.sh/uv/). Then:

```
git clone https://github.com/RahulBagchi0817/sprint-kitchen && cd sprint-kitchen
git checkout 03-mcp
uv run sk run
```

Open http://127.0.0.1:8000. Without an API key it runs in **demo mode** and replays recorded
conversations with the named characters. To chat freely, copy `.env.example` to `.env` and add
your Anthropic API key. No git? Download the zip from this tag's release on GitHub.

## Try this

1. Sign in as **Leo** and ask where his order is. The agent finds `get_tracking` on the Couriers
   server. Look at the courier's note in **World**: there's something odd hidden in it.
2. Connect the Orders server to Claude Desktop ([how](docs/claude-desktop.md)) and ask about Sam's order.
3. Then connect Payments too, and see what Claude Desktop can do with it.

## Commands

| Command | What it does |
|---|---|
| `uv run sk run` | Start the support desk |
| `uv run sk reset` | Rebuild the world from the seed |
| `uv run sk chat sam` | Chat in the terminal as a character (needs a key) |
| `uv run sk play priya` | Replay a recorded scenario in the terminal |
| `uv run sk record` | Record the scenarios for demo mode (needs a key) |
| `uv run pytest` | Run the tests |

## What's where

```
sprint_kitchen.toml     the fixed "now", the seed, the model, the turn limit
src/sprint_kitchen/
  agent/loop.py         the agent loop
  agent/tools.py        connects to the MCP servers and offers their tools to the model
  agent/prompt.py       the system prompt
  agent/context.py      what the model sees: the customer card, policy page, plain sentences
  model.py              the only file that talks to Claude
  systems/              Orders, Customers, Couriers, Payments, Policy: each owns its own data
                        and is its own MCP server (server.py)
  desk/                 the web app: chat, world inspector, outbox
  seed/                 the named characters and the generated background data
recordings/             real conversations, replayed in demo mode
docs/DESIGN.md          the whole plan
```

Sprint Kitchen, its customers, orders and addresses are all made up. No real money moves.

MIT licence.
