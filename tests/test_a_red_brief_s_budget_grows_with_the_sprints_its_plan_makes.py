"""A red brief's whole-run budget scales with the sprints its plan makes (owner 2026-12-07); the measured bands stay."""
from app.graph import run_fit


def _red_measures(sprints: int) -> dict:
    return {"criteria": 17, "sprints": sprints}


def test_a_plan_of_six_sprints_has_more_minutes_than_the_band_floor():
    fit = run_fit.fit_of(_red_measures(6))
    assert fit["verdict"] == run_fit.RED
    assert fit["budget_minutes"] == 720


def test_a_plan_of_four_sprints_keeps_the_band_budget():
    assert run_fit.fit_of(_red_measures(4))["budget_minutes"] == 480


def test_the_budget_never_falls_below_the_band_for_a_short_plan():
    assert run_fit.fit_of({"criteria": 40, "sprints": 2})["budget_minutes"] == 480


def test_green_and_amber_budgets_do_not_scale():
    assert run_fit.budget_minutes(run_fit.GREEN, sprints=9) == 240
    assert run_fit.budget_minutes(run_fit.AMBER, sprints=9) == 360


def test_the_plan_widens_the_fit_the_run_is_held_to():
    start = run_fit.fit_of({"criteria": 17})
    again = run_fit.with_the_plan(
        {**start, "measures": {"criteria": 17}}, 6)
    assert again["budget_minutes"] == 720
