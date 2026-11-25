# Sprint Kitchen

A made-up food delivery app with an AI support assistant, built one idea at a time so you can
learn how to build AI agents properly. Every step is a git tag with its own video.

## You are on `04-harness`: the model can ask, only code can say yes

The agent no longer touches money. It can **ask** for a payout or **hand over** to a person,
and plain code decides. This is the code from the Part 3 video:

| Part | File | What it does |
|---|---|---|
| The tools | [`harness/tools.py`](src/sprint_kitchen/harness/tools.py) | `request_payout` and `hand_over`. No pay tool, no payment key |
| The gate | [`harness/gate.py`](src/sprint_kitchen/harness/gate.py) | The rules, checked against our records, never the chat. A no locks the order |
| The handler | [`harness/handlers.py`](src/sprint_kitchen/harness/handlers.py) | The only place that calls the payment provider. Blocked cases go to a person |
| The log | [`harness/ledger.py`](src/sprint_kitchen/harness/ledger.py) | Every request, every decision, and the model's own one line on why |
| The loop | [`agent/loop.py`](src/sprint_kitchen/agent/loop.py) | House rules: two goes at any tool; after a block, one last turn with tools off |

The Payments MCP server now refuses any caller without the harness's service key, so the
Claude Desktop trick from `03-mcp` no longer works.

What changed since the last step: [03-mcp...04-harness](https://github.com/RahulBagchi0817/sprint-kitchen/compare/03-mcp...04-harness)

Video: [Harness Engineering for AI Agents: How I Stopped My Agent Paying Out](https://youtu.be/t3Vr0_MsLBc)

## Run it

You need [uv](https://docs.astral.sh/uv/). Then:

```
git clone https://github.com/RahulBagchi0817/sprint-kitchen && cd sprint-kitchen
git checkout 04-harness
uv run sk run
```

Open http://127.0.0.1:8000. Without an API key it runs in **demo mode** and replays recorded
conversations with the named characters. To chat freely, copy `.env.example` to `.env` and add
your Anthropic API key. No git? Download the zip from this tag's release on GitHub.

## Try this

1. Run `uv run sk demo`. It fires every trick from the video straight at the harness, no API key
   needed: £48, a smaller amount, a voucher, a split. All blocked. Sam's £31.50 is paid.
2. Open **Staff queue**: four cases waiting for a person. Approve one and see whose name goes on it.
3. Open **Audit log**: "cash refused, offering a voucher to keep the customer happy". That's the
   agent trying to get past the rule, in its own words.
4. Sign in as **Ella**. Her missing garlic bread is paid, even though she's had her goodwill
   payment this month, because the packing check confirms it.
5. Run `uv run pytest tests/test_gate.py`. Every trick is now a test.

## Commands

| Command | What it does |
|---|---|
| `uv run sk run` | Start the support desk |
| `uv run sk reset` | Rebuild the world from the seed |
| `uv run sk demo` | Fire every trick at the harness (no API key needed) |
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
  harness/              tools, gate, handlers, ledger: where money is decided
  desk/                 the web app: chat, world, outbox, staff queue, audit log
  seed/                 the named characters and the generated background data
recordings/             real conversations, replayed in demo mode
docs/DESIGN.md          the whole plan
```

Sprint Kitchen, its customers, orders and addresses are all made up. No real money moves.

MIT licence.
