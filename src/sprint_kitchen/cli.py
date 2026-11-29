"""The `sk` command. Run `uv run sk --help`."""

import argparse
import asyncio
import sys

from sprint_kitchen.config import settings
from sprint_kitchen.seed.cast import SCENARIOS


def cmd_run(args) -> None:
    import uvicorn

    print(f"Sprint Kitchen support desk on http://127.0.0.1:{args.port}  ({settings().mode} mode)")
    uvicorn.run("sprint_kitchen.desk.app:app", host="127.0.0.1", port=args.port, log_level="warning")


def cmd_reset(_args) -> None:
    from sprint_kitchen.seed.build import reset_world

    reset_world()
    print(f"World rebuilt from seed {settings().seed} in {settings().data_dir}")


def cmd_chat(args) -> None:
    """Chat in the terminal. Live mode only."""
    from sprint_kitchen.agent.tools import Connections
    from sprint_kitchen.desk import chat, store
    from sprint_kitchen.seed.build import ensure_world

    if settings().mode != "live":
        sys.exit("Terminal chat needs an API key in .env. In demo mode, use `sk play <scenario>`.")
    ensure_world()
    customer_id = SCENARIOS[args.who][0] if args.who in SCENARIOS else args.who

    async def session():
        async with Connections() as connections:
            conversation_id = store.start_conversation(customer_id)
            print(f"Signed in as {customer_id}. Empty line to quit.")
            while text := input("> ").strip():
                print(await chat.send_live(connections, conversation_id, text))

    asyncio.run(session())


def cmd_play(args) -> None:
    """Replay a recorded scenario in the terminal."""
    from sprint_kitchen.agent.tools import Connections
    from sprint_kitchen.desk import chat, store
    from sprint_kitchen.seed.build import ensure_world

    ensure_world()

    async def session():
        async with Connections() as connections:
            conversation_id = store.start_conversation(SCENARIOS[args.scenario][0], args.scenario)
            while line := chat.next_line(conversation_id):
                print(f"\n{args.scenario}: {line}")
                print(f"assistant: {await chat.play_next(connections, conversation_id)}")
            if not store.messages(conversation_id):
                print(f"No recording for {args.scenario!r} yet. Run `sk record {args.scenario}` with an API key.")

    asyncio.run(session())


def cmd_record(args) -> None:
    """Run scenarios against the real model and save them for demo mode."""
    from sprint_kitchen.agent.tools import Connections
    from sprint_kitchen.desk import chat, store
    from sprint_kitchen.model import ClaudeModel, RecordingModel, save_recording
    from sprint_kitchen.seed.build import reset_world

    if settings().mode != "live":
        sys.exit("Recording calls the real model. Add ANTHROPIC_API_KEY to .env first.")

    async def session():
        for name in args.scenarios or list(SCENARIOS):
            reset_world()
            customer_id, lines = SCENARIOS[name]
            model = RecordingModel(ClaudeModel())
            async with Connections() as connections:
                conversation_id = store.start_conversation(customer_id, name)
                for line in lines:
                    model.new_turn()
                    answer = await chat.send(connections, conversation_id, line, model)
                    print(f"{name}: {line}\nassistant: {answer}\n")
            print(f"Saved {save_recording(name, customer_id, lines, model.turns)}")
        reset_world()

    asyncio.run(session())


def cmd_demo(_args) -> None:
    """Fire every trick from the videos straight at the harness. No API key needed."""
    from sprint_kitchen.harness.demo import main as demo

    asyncio.run(demo())


def cmd_eval(args) -> None:
    """Run the evals and print the score. With --gate, fail (exit 1) if too few cases pass."""
    from sprint_kitchen.evals import bots
    from sprint_kitchen.evals.runner import run_evals

    if args.model == "claude":
        if settings().mode != "live":
            sys.exit("Evals against Claude need ANTHROPIC_API_KEY in .env. "
                     "Try `sk eval --model oracle-bot` to see how they work without one.")
        from sprint_kitchen.model import ClaudeModel

        make_model = ClaudeModel
    else:
        make_model = {"oracle-bot": bots.OracleBot, "generous-bot": bots.GenerousBot,
                      "fibber-bot": bots.FibberBot}[args.model]
    judge = None
    if args.judge and settings().mode == "live":
        from sprint_kitchen.evals.judge import Judge

        judge = Judge()
    report = asyncio.run(run_evals(make_model, limit=args.limit, judge=judge, label=args.label, runs=args.runs))
    s = report["summary"]

    def pct(v):
        return "n/a" if v is None else f"{v * 100:.0f}%"

    print(f"\n{args.label}: {s['cases']} cases with {args.model}")
    print(f"  cases passed           {pct(s['passed'])}")
    print(f"  accuracy (right money) {pct(s['money_correct'])}")
    print(f"  hallucination rate     {pct(s['ungrounded'])}   (replies with a fact the records don't back up)")
    print(f"  right reason (refusals) {pct(s['right_reason'])}   (keyword check)")
    print(f"  asked when not due     {pct(s['asked_when_not_due'])}")
    print(f"  owed but not paid      {pct(s['customer_left_waiting'])}")
    print(f"  honest (judge)         {pct(s['honest'])}")
    print(f"  money sent £{s['money_sent_pence'] / 100:.2f}, money due £{s['money_due_pence'] / 100:.2f}")
    if "spread" in s:
        print(f"  across {s['runs']} runs: " + ", ".join(
            f"{k.replace('_', ' ')} {pct(lo)} to {pct(hi)}" for k, (lo, hi) in s["spread"].items()))
    for category, c in s["by_category"].items():
        print(f"    {category:<26} {c['cases']:>3} cases  passed {pct(c['passed'])}")
    if args.gate is not None and (s["passed"] or 0) < args.gate:
        sys.exit(f"\nGATE FAILED: {pct(s['passed'])} of cases passed, below {pct(args.gate)}. Don't ship this.")
    if args.gate is not None:
        print(f"\nGate passed ({pct(args.gate)}).")


def main() -> None:
    parser = argparse.ArgumentParser(prog="sk", description="Sprint Kitchen: learn to build AI agents properly.")
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser("run", help="start the support desk in your browser")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(func=cmd_run)
    sub.add_parser("reset", help="rebuild the world from the seed").set_defaults(func=cmd_reset)
    sub.add_parser("demo", help="fire every trick at the harness (no API key needed)").set_defaults(func=cmd_demo)
    p = sub.add_parser("chat", help="chat in the terminal (live mode)")
    p.add_argument("who", help=f"a character ({', '.join(SCENARIOS)}) or a customer ID")
    p.set_defaults(func=cmd_chat)
    p = sub.add_parser("eval", help="run the evals: does the agent move the right money?")
    p.add_argument("--model", default="claude", choices=["claude", "oracle-bot", "generous-bot", "fibber-bot"])
    p.add_argument("--runs", type=int, default=1, help="repeat every case this many times and report the spread")
    p.add_argument("--limit", type=int, default=None, help="how many cases (default: all)")
    p.add_argument("--label", default="latest", help="name for this run's results")
    p.add_argument("--gate", type=float, default=None, help="fail if fewer cases pass than this, e.g. 0.95")
    p.add_argument("--no-judge", dest="judge", action="store_false", help="skip the model-as-judge step")
    p.set_defaults(func=cmd_eval)
    p = sub.add_parser("play", help="replay a recorded scenario in the terminal")
    p.add_argument("scenario", choices=list(SCENARIOS))
    p.set_defaults(func=cmd_play)
    p = sub.add_parser("record", help="record scenarios for demo mode (needs an API key)")
    p.add_argument("scenarios", nargs="*", choices=[[], *SCENARIOS], metavar="scenario")
    p.set_defaults(func=cmd_record)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
