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
