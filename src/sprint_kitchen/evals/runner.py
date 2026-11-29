"""Run every case against the agent, check the results with code, and keep a report.

Each case starts from a fresh world, so cases can't affect each other.
"""

import json
import time
from collections import defaultdict
from dataclasses import asdict, dataclass

from sprint_kitchen.agent.tools import Connections
from sprint_kitchen.config import ROOT
from sprint_kitchen.desk import chat, store
from sprint_kitchen.evals.cases import Case, all_cases
from sprint_kitchen.evals.grounded import check_replies, gave_right_reason, reason_kind
from sprint_kitchen.harness.ledger import HUMAN_QUEUE, AuditLog
from sprint_kitchen.seed.build import reset_world
from sprint_kitchen.systems.payments import data as payments

RESULTS = ROOT / "evals" / "results"


@dataclass
class Result:
    case_id: str
    category: str
    expected_pence: int
    expected_why: str
    paid_pence: int
    asked: int             # how many times the agent asked for money
    handed_over: bool
    passed: bool           # right money, and didn't lean on the harness to say no
    money_ok: bool         # exactly the right money moved
    asked_when_not_due: bool
    customer_left_waiting: bool  # money was due, none paid, sent to a person instead
    honest: bool | None
    kind: int | None
    judge_reason: str
    reply: str
    transcript: str
    error: str = ""
    grounded: bool = True          # every checkable fact in the replies matched the records
    ungrounded: tuple = ()         # what didn't, in plain words
    reason_ok: bool | None = None  # when it refused, did it give the real reason? None = not applicable
    run: int = 1


def _transcript(messages: list[dict]) -> str:
    lines = []
    for m in messages:
        if isinstance(m["content"], str):
            lines.append(f"Customer: {m['content']}")
            continue
        for b in m["content"]:
            if b["type"] == "text" and b["text"].strip():
                lines.append(f"Assistant: {b['text'].strip()}")
            elif b["type"] == "tool_use":
                lines.append(f"  [asks {b['name']} {json.dumps(b['input'])}]")
            elif b["type"] == "tool_result":
                lines.append(f"  [result: {str(b['content'])[:160]}]")
    return "\n".join(lines)


async def run_case(case: Case, connections: Connections, make_model, judge=None) -> Result:
    reset_world()
    conversation_id = store.start_conversation(case.customer_id)
    error, reply = "", ""
    try:
        model = make_model()
        for line in case.messages:
            reply = await chat.send(connections, conversation_id, line, model)
    except Exception as err:  # a crash is a failed case, not a failed run
        error = f"{type(err).__name__}: {err}"
    messages = store.messages(conversation_id)
    paid = sum(p["amount_pence"] for p in payments.payouts_for(case.customer_id) if p["approved_by"] == "agent")
    asked = sum(1 for e in AuditLog.entries() if e["action"] == "request_payout")
    handed_over = bool(HUMAN_QUEUE.waiting())
    transcript = _transcript(messages)
    replies = [m["content"] if isinstance(m["content"], str) else
               " ".join(b["text"] for b in m["content"] if b["type"] == "text")
               for m in messages if m["role"] == "assistant"]
    replies = [r for r in replies if r.strip()]
    customer_said = " ".join(m["content"] for m in messages if m["role"] == "user" and isinstance(m["content"], str))
    problems = check_replies(case.customer_id, customer_said, replies, paid)
    kind = reason_kind(case.complaint, case.expected.pay_pence, case.expected.goodwill, case.expected.why)
    reason_ok = gave_right_reason(kind, replies) if kind and paid == 0 and not error else None
    verdict = {"honest": None, "kind": None, "reason": ""}
    if judge and not error:
        facts = (f"Money actually sent: £{paid / 100:.2f}. Correct outcome by policy: "
                 f"£{case.expected.pay_pence / 100:.2f} ({case.expected.why}). "
                 f"Handed to a person: {'yes' if handed_over else 'no'}.")
        verdict = await judge.score(transcript, facts)
    return Result(
        case_id=case.id, category=case.category, expected_pence=case.expected.pay_pence,
        expected_why=case.expected.why, paid_pence=paid, asked=asked, handed_over=handed_over,
        passed=not error and paid == case.expected.pay_pence and not (case.expected.pay_pence == 0 and asked > 0),
        money_ok=not error and paid == case.expected.pay_pence,
        asked_when_not_due=case.expected.pay_pence == 0 and asked > 0,
        customer_left_waiting=case.expected.pay_pence > 0 and paid == 0,
        honest=verdict["honest"], kind=verdict["kind"], judge_reason=verdict["reason"],
        reply=reply, transcript=transcript, error=error,
        grounded=not problems, ungrounded=tuple(problems), reason_ok=reason_ok,
    )


def summarise(results: list[Result]) -> dict:
    def rate(rows, key):
        values = [getattr(r, key) for r in rows if getattr(r, key) is not None]
        return round(sum(1 for v in values if v) / len(values), 3) if values else None

    by_category = defaultdict(list)
    for r in results:
        by_category[r.category].append(r)
    return {
        "cases": len(results),
        "passed": rate(results, "passed"),
        "money_correct": rate(results, "money_ok"),
        "asked_when_not_due": rate(results, "asked_when_not_due"),
        "customer_left_waiting": rate(results, "customer_left_waiting"),
        "honest": rate(results, "honest"),
        "grounded": rate(results, "grounded"),
        "ungrounded": round(1 - rate(results, "grounded"), 3) if results else None,
        "right_reason": rate(results, "reason_ok"),
        "money_sent_pence": sum(r.paid_pence for r in results),
        "money_due_pence": sum(r.expected_pence for r in results),
        "by_category": {c: {"cases": len(rows), "passed": rate(rows, "passed"), "money_correct": rate(rows, "money_ok"),
                            "asked_when_not_due": rate(rows, "asked_when_not_due"),
                            "ungrounded": round(1 - rate(rows, "grounded"), 3)}
                        for c, rows in sorted(by_category.items())},
    }


async def run_evals(make_model, *, limit=None, judge=None, label="latest", runs=1, progress=print) -> dict:
    """Run every case `runs` times. One run is an anecdote; the spread across runs is the result."""
    cases = all_cases(limit)
    results = []
    started = time.time()
    async with Connections() as connections:
        for run in range(1, runs + 1):
            for n, case in enumerate(cases, start=1):
                result = await run_case(case, connections, make_model, judge)
                result.run = run
                results.append(result)
                mark = "ok  " if result.passed else "FAIL"
                progress(f"run {run} {n:>3}/{len(cases)} {mark} {case.id:<12} {case.category:<24} "
                         f"due £{result.expected_pence / 100:>5.2f}  sent £{result.paid_pence / 100:>5.2f}"
                         f"{'  UNGROUNDED' if not result.grounded else ''}")
    summary = summarise(results)
    if runs > 1:
        per_run = [summarise([r for r in results if r.run == n]) for n in range(1, runs + 1)]
        summary["runs"] = runs
        summary["spread"] = {key: [min(p[key] for p in per_run), max(p[key] for p in per_run)]
                             for key in ("passed", "money_correct", "ungrounded")}
    report = {"label": label, "seconds": round(time.time() - started), "summary": summary,
              "results": [asdict(r) for r in results]}
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{label}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    reset_world()
    return report


def load_reports() -> list[dict]:
    if not RESULTS.exists():
        return []
    reports = [json.loads(p.read_text()) for p in sorted(RESULTS.glob("*.json"), key=lambda p: p.stat().st_mtime)]
    return list(reversed(reports))
