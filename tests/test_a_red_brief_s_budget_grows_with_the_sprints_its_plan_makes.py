"""A red brief's whole-run budget scales with the sprints its plan makes (owner 2026-12-07); the measured bands stay."""
import pytest

from app.graph import run_fit


@pytest.mark.parametrize("criteria, sprints, minutes", [
    pytest.param(17, 6, 720, id="six-sprints-has-more-than-the-band-floor"),
    pytest.param(17, 4, 480, id="four-sprints-keeps-the-band-budget"),
    pytest.param(40, 2, 480, id="never-below-the-band-for-a-short-plan"),
])
def test_a_red_plan_s_budget_follows_its_sprints(criteria, sprints, minutes):
    fit = run_fit.fit_of({"criteria": criteria, "sprints": sprints})
    assert fit["verdict"] == run_fit.RED
    assert fit["budget_minutes"] == minutes


def test_green_and_amber_budgets_do_not_scale():
    assert run_fit.budget_minutes(run_fit.GREEN, sprints=9) == 240
    assert run_fit.budget_minutes(run_fit.AMBER, sprints=9) == 360


def test_the_plan_widens_the_fit_the_run_is_held_to():
    start = run_fit.fit_of({"criteria": 17})
    again = run_fit.with_the_plan(
        {**start, "measures": {"criteria": 17}}, 6)
    assert again["budget_minutes"] == 720
