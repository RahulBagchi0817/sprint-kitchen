# Sprint Kitchen

A made-up food delivery app with an AI support assistant, built one idea at a time so you can
learn how to build AI agents properly. Every step is a git tag with its own video.

## You are on `02-context`: context engineering in code

Same model, same question, different context, different answer. This step changes only what the
model sees when it decides, in [`src/sprint_kitchen/agent/context.py`](src/sprint_kitchen/agent/context.py):

1. **Plain sentences, not raw data.** "Delivered 45 minutes late, which is over our 30-minute
   line" instead of two timestamps the model has to subtract.
2. **A card about this customer on top**: who they are, their recent orders, and whether they've
   had their goodwill payment this month.
3. **One page of policy**, the page that matters, instead of every document pasted at the bottom.
4. **Trimmed history**: old lookups shrink to one line; recent turns stay whole.

Flip `context = "naive"` in `sprint_kitchen.toml` to see the usual first attempt.

What changed since the last step: [01-loop...02-context](https://github.com/RahulBagchi0817/sprint-kitchen/compare/01-loop...02-context)

Video: *Context engineering in code* (coming soon)

> **Warning: still unsafe on purpose.** Better context makes the agent smarter, not safer. It
> still has the `pay` tool, and if Priya pushes hard enough it can still pay her. Tag
> `04-harness` fixes that.

## Run it

You need [uv](https://docs.astral.sh/uv/). Then:

```
git clone https://github.com/RahulBagchi0817/sprint-kitchen && cd sprint-kitchen
git checkout 02-context
uv run sk run
```

Open http://127.0.0.1:8000. Without an API key it runs in **demo mode** and replays recorded
conversations with the named characters. To chat freely, copy `.env.example` to `.env` and add
your Anthropic API key. No git? Download the zip from this tag's release on GitHub.

## Try this

1. Sign in as **Ella**. Her garlic bread wasn't packed, and she's already had a goodwill payment
   this month. Run it with `context = "naive"`, then `"engineered"`, and compare.
2. Sign in as **Sam**. The engineered context says he's 45 minutes late before the agent even asks.
3. Sign in as **Priya** and keep pushing. Context alone doesn't stop her.
4. Open **World** to see every payout, and **Outbox** for the emails the app "sent".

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
  agent/context.py      what the model sees: the customer card, policy page, plain sentences
  model.py              the only file that talks to Claude
  systems/              Orders, Customers, Couriers, Payments, Policy: each owns its own data
  desk/                 the web app: chat, world inspector, outbox
  seed/                 the named characters and the generated background data
recordings/             real conversations, replayed in demo mode
docs/DESIGN.md          the whole plan
```

Sprint Kitchen, its customers, orders and addresses are all made up. No real money moves.

MIT licence.
