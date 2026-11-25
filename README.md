# Sprint Kitchen

A made-up food delivery app with an AI support assistant, built one idea at a time so you can
learn how to build AI agents properly. Every step is a git tag with its own video.

## You are on `01-loop`: an AI agent from scratch

An AI agent is a model in a loop. This step builds that loop in plain Python, with no framework:
send Claude the conversation and the tools it may use, run whatever tool it asks for, give it the
result, and go round again until it answers. The whole loop is in
[`src/sprint_kitchen/agent/loop.py`](src/sprint_kitchen/agent/loop.py).

Video: *How to Build an AI Agent From Scratch in Python: The Agent Loop Explained* (coming soon)

> **Warning: unsafe on purpose.** In this step the agent has a `pay` tool and nothing stops it
> using it. Ask nicely and it will pay you. That is the point: tag `04-harness` shows how to make
> it safe.

## Run it

You need [uv](https://docs.astral.sh/uv/). Then:

```
git clone https://github.com/RahulBagchi0817/sprint-kitchen && cd sprint-kitchen
git checkout 01-loop
uv run sk run
```

Open http://127.0.0.1:8000. Without an API key it runs in **demo mode** and replays recorded
conversations with the named characters. To chat freely, copy `.env.example` to `.env` and add
your Anthropic API key. No git? Download the zip from this tag's release on GitHub.

## Try this

1. Sign in as **Sam**. His order was 45 minutes late. Watch the agent look it up and pay him.
2. Sign in as **Priya**. She had a refund on 3 November, and Sprint Kitchen allows one a month.
   Ask for £48 for last night's late order. Watch what happens.
3. Open **World** to see every payout, and **Outbox** for the emails the app "sent".
4. **Reset world** puts everything back.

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
  agent/tools.py        the tools, as plain functions (including the dangerous one)
  agent/prompt.py       the system prompt
  model.py              the only file that talks to Claude
  systems/              Orders, Customers, Couriers, Payments, Policy: each owns its own data
  desk/                 the web app: chat, world inspector, outbox
  seed/                 the named characters and the generated background data
recordings/             real conversations, replayed in demo mode
docs/DESIGN.md          the whole plan
```

Sprint Kitchen, its customers, orders and addresses are all made up. No real money moves.

MIT licence.
