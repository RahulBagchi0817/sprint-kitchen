"""The Sprint Kitchen support desk: customer chat, the world inspector and the email outbox."""

import json
import random
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from sprint_kitchen.agent.tools import Connections
from sprint_kitchen.config import now, settings
from sprint_kitchen.desk import chat, store
from sprint_kitchen.harness import handlers
from sprint_kitchen.harness.ledger import HUMAN_QUEUE, AuditLog
from sprint_kitchen.seed.build import ensure_world, reset_world
from sprint_kitchen.seed.cast import SCENARIOS
from sprint_kitchen.systems.couriers import data as couriers
from sprint_kitchen.systems.customers import data as customers
from sprint_kitchen.systems.orders import data as orders
from sprint_kitchen.systems.payments import data as payments
from sprint_kitchen.systems.policy import data as policy

HERE = Path(__file__).parent
SCENARIO_FOR = {customer_id: name for name, (customer_id, _) in SCENARIOS.items()}


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_world()
    async with Connections() as connections:  # one connection to each system's MCP server
        app.state.connections = connections
        yield


app = FastAPI(title="Sprint Kitchen", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")


def page(request: Request, name: str, **values) -> HTMLResponse:
    cast = [c for c in customers.all_customers() if c["is_cast"]]
    return templates.TemplateResponse(request, name, {"mode": settings().mode, "now": now(), "cast": cast, **values})


def chat_items(messages: list[dict]) -> list[dict]:
    """Turn raw model messages into what the chat page shows: words, and which tools were used."""
    items, by_id = [], {}
    for message in messages:
        content = message["content"]
        if isinstance(content, str):
            items.append({"who": "customer", "text": content})
            continue
        for block in content:
            if block["type"] == "text" and block["text"].strip():
                items.append({"who": "assistant", "text": block["text"]})
            elif block["type"] == "tool_use":
                item = {"who": "tool", "name": block["name"], "input": json.dumps(block["input"]), "result": ""}
                by_id[block["id"]] = item
                items.append(item)
            elif block["type"] == "tool_result" and block["tool_use_id"] in by_id:
                by_id[block["tool_use_id"]]["result"] = block["content"]
                by_id[block["tool_use_id"]]["failed"] = block.get("is_error", False)
    return items


def chat_values(conversation_id: int) -> dict:
    conversation = store.conversation(conversation_id)
    return {
        "conversation": conversation,
        "customer": customers.get_customer(conversation["customer_id"]),
        "items": chat_items(store.messages(conversation_id)),
        "next_line": chat.next_line(conversation_id),
        "scenario": conversation["scenario"],
    }


@app.get("/")
def home():
    return RedirectResponse("/chat/C-002")


@app.get("/chat/{customer_id}")
def new_chat(customer_id: str):
    if customer_id == "random":
        customer_id = random.choice([c["id"] for c in customers.all_customers() if not c["is_cast"]])
    conversation_id = store.start_conversation(customer_id, SCENARIO_FOR.get(customer_id))
    return RedirectResponse(f"/c/{conversation_id}", status_code=303)


@app.get("/c/{conversation_id}", response_class=HTMLResponse)
def chat_page(request: Request, conversation_id: int):
    return page(request, "chat.html", **chat_values(conversation_id))


@app.post("/c/{conversation_id}/send", response_class=HTMLResponse)
async def send(request: Request, conversation_id: int, text: str = Form(...)):
    error = None
    if settings().mode != "live":
        error = "Demo mode replays recorded scenarios. Add an API key to .env to chat freely."
    elif text.strip():
        if text.strip() == chat.next_line(conversation_id):
            store.advance(conversation_id)  # live mode, following the scenario's script
        await chat.send_live(request.app.state.connections, conversation_id, text.strip())
    return page(request, "_messages.html", error=error, **chat_values(conversation_id))


@app.post("/c/{conversation_id}/next", response_class=HTMLResponse)
async def play_next(request: Request, conversation_id: int):
    await chat.play_next(request.app.state.connections, conversation_id)
    return page(request, "_messages.html", **chat_values(conversation_id))


@app.get("/world", response_class=HTMLResponse)
def world(request: Request):
    cast_ids = {c["id"] for c in customers.all_customers() if c["is_cast"]}
    every_order = orders.all_orders()
    return page(
        request, "world.html",
        customers=[c for c in customers.all_customers() if c["is_cast"]],
        background_count=len(customers.all_customers()) - len(cast_ids),
        orders=[o for o in every_order if o["customer_id"] in cast_ids],
        order_count=len(every_order),
        events=[e for e in couriers.all_events() if orders.get_order(e["order_id"])["customer_id"] in cast_ids],
        payouts=payments.all_payouts(),
        policy=policy.sections(),
    )


@app.post("/world/reset")
def reset():
    reset_world()
    return RedirectResponse("/world", status_code=303)


@app.get("/outbox", response_class=HTMLResponse)
def outbox(request: Request):
    return page(request, "outbox.html", emails=store.outbox())


@app.get("/queue", response_class=HTMLResponse)
def queue(request: Request):
    return page(request, "queue.html", cases=list(reversed(HUMAN_QUEUE.all())))


@app.post("/queue/{case_id}")
async def decide(request: Request, case_id: int, action: str = Form(...), staff: str = Form("Jo"),
                 note: str = Form("")):
    await handlers.staff_decision(request.app.state.connections, case_id, approve=action == "approve",
                                  staff=staff.strip() or "Jo", note=note.strip())
    return RedirectResponse("/queue", status_code=303)


@app.get("/audit", response_class=HTMLResponse)
def audit(request: Request):
    return page(request, "audit.html", entries=AuditLog.entries())


@app.get("/audit.jsonl", response_class=PlainTextResponse)
def audit_export():
    return AuditLog.jsonl()


@app.get("/evals", response_class=HTMLResponse)
def evals(request: Request):
    from sprint_kitchen.evals.runner import load_reports

    reports = load_reports()
    failures = [r for r in reports[0]["results"] if not r["passed"]][:30] if reports else []
    return page(request, "evals.html", reports=reports, failures=failures)
