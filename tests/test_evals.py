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
