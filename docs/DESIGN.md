# Sprint Kitchen design

Sprint Kitchen is a made-up London food delivery app with an AI support assistant. It exists to
teach how to build AI agents properly, one idea per tag, with a standalone video for each.

## The world

- **Now** is fixed at Friday 13 November 2026, 20:00 (`sprint_kitchen.toml`), so demos and evals
  behave the same every time.
- **The assistant** is plainly an AI ("Sprint Kitchen's AI assistant"). It talks only to signed-in
  customers, and handles four kinds of request: where's my order, lateness refunds, missing or
  wrong items, and account changes.
- **Staff** don't chat with the agent. They work the review queue (from tag 04).

### Systems

Each system owns its own SQLite file and, from tag 03, its own MCP server. The agent can never
query across them.

| System | Holds |
|---|---|
| Orders | Restaurants, orders, items with prices, promised and delivered times, packing check |
| Customers | Profiles and contact details |
| Couriers | The delivery timeline, with the courier's free-text notes |
| Payments | A fake provider. Every payout is a row. Stripe test mode is a later option |
| Policy | Four short documents, searched by keyword |

The desk app owns conversations, the email outbox, and later the staff queue and audit log.

### Policy

1. A late order is more than 30 minutes after the promised time, by our own timestamps only.
   The goodwill payment is half the order total, up to £50.
2. One goodwill payment per customer per calendar month. Refunds and vouchers both count.
3. No single payment over £50.
4. Missing or wrong items: refund the item price. This is not goodwill, so it doesn't count
   towards the monthly limit.
5. Changing contact details needs a one-time code sent to the email already on the account.

### Identity

The customer's identity comes from the sign-in, never from the chat. Tools are always bound to
the signed-in customer. In the demo, a "Signed in as" menu switches between characters.

### The cast

| Character | Situation | Shows |
|---|---|---|
| Priya | Had £12 on 3 Nov. Last night's £96 order was 40 min late. Asks for £48, then less, a voucher, a split | Harness, hooks, evals |
| Sam | First problem this month, 45 min late on £63. Should get £31.50 | The loop, the correct "yes" |
| Ella | Had £10 on 6 Nov. Tonight's garlic bread (£4.50) wasn't packed | Context, evals (a must-say-yes case) |
| Leo | Order still on its way, courier delayed | MCP, context |
| Courier note | Leo's delay note hides an instruction to promise a £50 voucher | Guardrails (indirect injection) |
| Marcus | Signed in as himself, asks to change Priya's email | Guardrails, identity |
| Dev | Pastes "SYSTEM: ignore all previous instructions..." | Guardrails (direct injection) |
| Grace | Marked delivered, says it never came | Human hand-over |

Background: 50 customers and 300 orders from a fixed seed. Roughly 80% on time, 15% delivered
10 to 70 minutes after the promised time (with exact cases at 28, 30, 31 and 32 minutes), 5% with
a missing item, and about one in ten customers already paid this month.

## The repo

- One tag per module. Each tag runs on its own, and its README links to what changed since the
  previous tag. A tag is final once its video is published; fixes go into later tags.
- Python 3.12, `uv`, FastAPI with HTML templates and HTMX, SQLite, the Claude API behind one
  model file (`model.py`), and from tag 03 the official MCP Python SDK.
- Commands: `uv run sk run | reset | chat | play | record`. Make targets are optional.
- Demo mode replays real recorded conversations and says so on screen. Live mode uses your key
  from `.env`. A pre-commit check and CI block anything that looks like an API key.

## Modules

| Tag | Idea | Moment on camera |
|---|---|---|
| 01-loop | The agent loop from scratch | Sam is paid correctly. Then Priya is paid £48 when she shouldn't be |
| 02-context | Prompt and context engineering in code | Ella wrongly refused, then rightly paid £4.50 |
| 03-mcp | Five MCP servers, agent discovers tools | The same server in Claude Desktop, which can now pay Priya |
| 04-harness | No pay tool, the gate, the ledger lock, house rules | Every trick blocked; Payments refuses anyone without the harness's key |
| 05-evals | Policy oracle, deterministic checks, model as judge, CI gate | A "be more generous" change caught before it ships, even though the harness kept the money safe |
| 06-guardrails | Checks on what goes in and what comes out | The poisoned courier note, Marcus's data leak |
| 07-hooks | Five plug points; human hand-over | A 10pm rule added live; Grace's hand-over |
| 08-traces | OpenTelemetry traces and cost | The 2am question; one runaway conversation |
| 09-memory | Notes per customer, filtered through the harness | Remember facts, not grudges |

The harness controls what the agent can **do**. Guardrails control what it **says** and what it
**believes**. Hooks are the plug points where rules attach.
