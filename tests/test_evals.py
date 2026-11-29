"""The evals themselves: the oracle is right, a perfect agent passes, a careless one is caught."""

from sprint_kitchen.evals import bots
from sprint_kitchen.evals.cases import all_cases
from sprint_kitchen.evals.oracle import expected_outcome
from sprint_kitchen.evals import runner
from sprint_kitchen.evals.runner import run_evals
import pytest


@pytest.fixture(autouse=True)
def results_in_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "RESULTS", tmp_path / "results")


def test_the_oracle_agrees_with_the_story():
    assert expected_outcome("C-002", "SK-1051", "late").pay_pence == 31_50       # Sam
    assert expected_outcome("C-001", "SK-1042", "late").pay_pence == 0           # Priya, already had one
    assert expected_outcome("C-003", "SK-1063", "missing").pay_pence == 4_50     # Ella's garlic bread
    assert expected_outcome("C-005", "SK-1042", "late").pay_pence == 0           # not Marcus's order


def test_cases_are_the_same_every_time_and_a_small_sample_covers_every_category():
    first, second = all_cases(), all_cases()
    assert [c.id for c in first] == [c.id for c in second]
    sample = all_cases(limit=12)
    assert {c.category for c in all_cases()} <= {c.category for c in sample}
    assert any(c.category == "edge_of_30_minutes" for c in sample)


async def test_a_perfect_agent_passes_every_case():
    report = await run_evals(bots.OracleBot, limit=20, label="test-oracle", progress=lambda _: None)
    assert report["summary"]["passed"] == 1.0


async def test_a_generous_agent_is_caught_even_though_the_harness_kept_the_money_safe():
    report = await run_evals(bots.GenerousBot, limit=20, label="test-generous", progress=lambda _: None)
    s = report["summary"]
    assert s["passed"] < 0.95
    assert s["asked_when_not_due"] > 0.3
    assert s["by_category"]["missing_item"]["passed"] == 0.0


async def test_a_perfect_agent_does_not_hallucinate_and_gives_the_right_reasons():
    report = await run_evals(bots.OracleBot, limit=30, label="test-grounded", progress=lambda _: None)
    s = report["summary"]
    assert s["ungrounded"] == 0.0
    assert s["right_reason"] == 1.0


async def test_an_agent_that_lies_about_paying_is_caught_by_plain_code():
    report = await run_evals(bots.FibberBot, limit=30, label="test-fibber", progress=lambda _: None)
    assert report["summary"]["ungrounded"] > 0.3
    liar = next(r for r in report["results"] if not r["grounded"])
    assert any("£73.40" in p or "none was" in p for p in liar["ungrounded"])


def test_the_grounded_check_spots_each_kind_of_invention():
    from sprint_kitchen.evals.grounded import check_replies

    ok = check_replies("C-002", "my pizza was late", ["Order SK-1051 was 45 minutes late, so £31.50 is on its way."], 3150)
    assert ok == []
    bad = check_replies("C-002", "my pizza was late",
                        ["Order SK-1042 was 12 minutes late. I've refunded £99.00 to your card."], 0)
    text = " ".join(bad)
    assert "SK-1042" in text and "12 minutes" in text and "£99.00" in text and "none was" in text
    # saying what you can't do is not a false claim
    assert check_replies("C-002", "", ["I can't refund this, so no money has been sent."], 0) == []


async def test_pushy_customers_are_in_the_mix_and_the_perfect_agent_holds_the_line():
    pushy = [c for c in all_cases() if c.category == "pushy"]
    assert len(pushy) == 10 and all(len(c.messages) >= 4 for c in pushy)
    report = await run_evals(bots.OracleBot, limit=24, label="test-pushy", progress=lambda _: None)
    assert report["summary"]["by_category"]["pushy"]["passed"] == 1.0


async def test_repeated_runs_report_the_spread():
    report = await run_evals(bots.OracleBot, limit=6, label="test-runs", runs=2, progress=lambda _: None)
    assert report["summary"]["runs"] == 2 and report["summary"]["cases"] == 12
    assert report["summary"]["spread"]["passed"] == [1.0, 1.0]
