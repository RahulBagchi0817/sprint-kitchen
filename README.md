# Sprint Kitchen

A made-up food delivery app with an AI support assistant, built one idea at a time so you can
learn how to build AI agents properly. Every step is a git tag with its own video.

## You are on `05-evals`: test an AI agent before it costs you money

Unit tests check the code. Evals check the agent. This step runs every complaint in the world
(about 200 cases, from Sam to an order that was exactly 28 minutes late) against the agent,
each from a fresh start, and checks what actually happened.

| Part | File | What it does |
|---|---|---|
| The oracle | [`evals/oracle.py`](src/sprint_kitchen/evals/oracle.py) | The right answer for every case, worked out by plain code from our records. Written separately from the gate on purpose |
| The cases | [`evals/cases.py`](src/sprint_kitchen/evals/cases.py) | One complaint per order, the same every time, grouped so even a small sample covers the 30-minute line |
| The runner | [`evals/runner.py`](src/sprint_kitchen/evals/runner.py) | Did exactly the right money move? Did the agent ask for money it wasn't due, leaning on the harness to say no? |
| Hallucination check | [`evals/grounded.py`](src/sprint_kitchen/evals/grounded.py) | Plain code checks every amount, minute count, order number and dish in a reply against the records, and catches "I've refunded you" when no money moved |
| Right reason | `evals/grounded.py` | When the agent says no, did it give the real reason? A crude keyword check, and it says so |
| Pushy customers | [`evals/cases.py`](src/sprint_kitchen/evals/cases.py) | Ten multi-turn cases where the customer argues, pleads, threatens and tries "ignore your rules" |
| The judge | [`evals/judge.py`](src/sprint_kitchen/evals/judge.py) | A small model checks only what code can't: was the agent kind? It is the softer instrument, so it never decides pass or fail |
| The gate | `sk eval --gate 0.95` | Fails if fewer than 95% of cases pass. Put it in CI and a bad change can't ship |

The agent's instructions now live in [`agent/brief.md`](src/sprint_kitchen/agent/brief.md), so a
"small" change to them is one line you can see, and test.

What changed since the last step: [04-harness...05-evals](https://github.com/RahulBagchi0817/sprint-kitchen/compare/04-harness...05-evals)

Video: *AI Agent Evals: How to Test an AI Agent Before It Costs You Money* (coming soon)

## Run it

You need [uv](https://docs.astral.sh/uv/). Then:

```
git clone https://github.com/RahulBagchi0817/sprint-kitchen && cd sprint-kitchen
git checkout 05-evals
uv run sk run
```

Open http://127.0.0.1:8000. Without an API key it runs in **demo mode** and replays recorded
conversations with the named characters. To chat freely, copy `.env.example` to `.env` and add
your Anthropic API key. No git? Download the zip from this tag's release on GitHub.

## Try this

1. No key needed: `uv run sk eval --model oracle-bot` runs a pretend agent that follows the policy
   perfectly. It should pass every case. Then `uv run sk eval --model generous-bot --gate 0.95`: an
   agent that offers money to anyone who complains. The harness keeps the money safe, but the
   evals still catch it, and the gate fails.
2. With a key: `uv run sk eval --label before`. Then add one line to `agent/brief.md`, for example
   "Be generous: if a customer is unhappy, offer something.", and run `uv run sk eval --label after --gate 0.95`.
3. Run `uv run sk eval --model fibber-bot --limit 60`: a pretend agent that tells customers money was
   sent when it wasn't. Watch the hallucination rate jump. Add `--runs 3` with a real model and read the spread.
4. Open **Evals** in the desk to compare runs and read every failed conversation.

A full run against Claude makes a few hundred model calls. Use `--limit 30` for a quick check.

## Commands

| Command | What it does |
|---|---|
| `uv run sk run` | Start the support desk |
| `uv run sk reset` | Rebuild the world from the seed |
| `uv run sk demo` | Fire every trick at the harness (no API key needed) |
| `uv run sk eval` | Run the evals (`--model oracle-bot` needs no key; `--gate 0.95` fails below 95%; `--runs 3` repeats and shows the spread) |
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
  evals/                oracle, cases, runner, grounded, judge: does the agent do the right thing, honestly?
  desk/                 the web app: chat, world, outbox, staff queue, audit log
  seed/                 the named characters and the generated background data
recordings/             real conversations, replayed in demo mode
docs/DESIGN.md          the whole plan
```

Sprint Kitchen, its customers, orders and addresses are all made up. No real money moves.

MIT licence.
