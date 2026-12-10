"""The two fresh held-out customer briefs' tests read a right product in any usual shape (release go/no-go).

`pantry-api` and `hours-cli` were written for the go/no-go on briefs the harness was never tuned on; their references
are still owed (`reference_pending`), so nothing in the suite ran their tests' readers. A reader too strict fails a
right product on a shape the brief leaves open; one too loose reads the entries as the totals. These hold the readers
to the usual shapes offline, with no service, no Node and no model.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS = ROOT / "benchmarks"
FRESH = ("pantry-api", "hours-cli")


def _conftest(name: str, product: Path, monkeypatch):
    monkeypatch.setenv("PRODUCT_DIR", str(product))
    spec = importlib.util.spec_from_file_location(f"fresh_{name.replace('-', '_')}", BENCHMARKS / name / "hidden" / "conftest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("name", FRESH)
def test_a_fresh_brief_is_held_out_with_its_tests_and_notes(name):
    bench = BENCHMARKS / name
    spec = json.loads((bench / "bench.json").read_text())

    assert spec["customer_brief"] and spec["held_out_since"] and spec["runner"] == "pytest"
    assert (bench / "hidden" / "conftest.py").read_bytes() == (bench / "quality" / "conftest.py").read_bytes()
    assert "Proven" in (bench / "NOTES.md").read_text()


@pytest.mark.parametrize("answer", [
    {"fridge": {"items": 3, "run_out": 1}, "freezer": {"items": 1, "run_out": 0}},
    {"locations": [{"location": "fridge", "total_quantity": 40, "different_items": 3, "out_of_stock": ["a"]},
                   {"location": "freezer", "different_items": 1, "out_of_stock": []}]},
    {"items_per_location": {"fridge": 3, "freezer": 1}, "run_out_per_location": {"fridge": 1, "freezer": 0}},
    [{"name": "fridge", "count": 3, "empty": 1}, {"name": "freezer", "count": 1, "empty": 0}],
], ids=["keyed by place", "rows with lists", "two maps", "rows named"])
def test_the_pantry_summary_is_read_in_any_usual_shape(answer, tmp_path, monkeypatch):
    pantry = _conftest("pantry-api", tmp_path, monkeypatch)

    found = pantry.summary_from(answer)

    assert found["fridge"] == {"kept": 3, "out": 1} and found["freezer"] == {"kept": 1, "out": 0}


def test_a_pantry_summary_of_quantities_alone_counts_nothing(tmp_path, monkeypatch):
    pantry = _conftest("pantry-api", tmp_path, monkeypatch)

    assert pantry.summary_from({"fridge": {"total_quantity": 12}, "freezer": {"quantity": 3}}) == {}


def test_a_pantry_list_names_its_items_however_it_is_grouped(tmp_path, monkeypatch):
    pantry = _conftest("pantry-api", tmp_path, monkeypatch)

    assert pantry.names_in(["milk", "eggs"]) == {"milk", "eggs"}
    assert pantry.names_in({"fridge": [{"id": 1, "name": "milk"}], "pantry": ["rice"]}) == {"milk", "rice"}


@pytest.mark.parametrize("report", [
    {"clients": {"acme": 6.75, "birchwood": 2, "cobalt": 1.75}, "total": 10.5},
    {"acme": 6.75, "birchwood": 2.0, "cobalt": 1.75, "total_hours": 10.5},
    {"report": [{"client": "acme", "minutes": 405}, {"client": "birchwood", "minutes": 120},
                {"client": "cobalt", "minutes": 105}], "grand_total": "10:30"},
    {"entries": [{"client": "acme", "hours": 2.5}, {"client": "acme", "hours": 4.25}, {"client": "birchwood", "hours": 2},
                 {"client": "cobalt", "hours": 1.75}],
     "by_client": {"acme": {"hours": 6.75}, "birchwood": {"hours": 2}, "cobalt": {"hours": 1.75}}, "total": "10h 30m"},
], ids=["keyed with a total", "flat", "rows in minutes", "entries beside the totals"])
def test_the_hours_report_is_read_in_any_usual_shape(report, tmp_path, monkeypatch):
    hours = _conftest("hours-cli", tmp_path, monkeypatch)

    found = hours.clients_of(report)

    assert {client: round(value, 3) for client, value in found.items()} == hours.ALL
    assert abs(hours.total_of(report) - 10.5) < 0.001


def test_a_readable_hours_report_shows_decimals_or_hours_and_minutes(tmp_path, monkeypatch):
    hours = _conftest("hours-cli", tmp_path, monkeypatch)

    assert hours.shows("acme 6.75 h", 6.75) and hours.shows("acme 6.8", 6.75) and hours.shows("acme 6:45", 6.75)
    assert hours.shows("acme: 6h 45m", 6.75) and not hours.shows("acme 7", 6.75)
    assert hours.names_the_line("hours: Line #3: 25:00 is not a time", 3) and hours.names_the_line("hours.txt:3: bad", 3)
    assert not hours.names_the_line("hours: 13:00-25:00 is not a time", 3)


@pytest.mark.parametrize("files, expected", [
    ({"package.json": {"bin": {"hours": "bin/hours.js", "other": "bin/other.js"}}, "bin/hours.js": "", "bin/other.js": ""},
     "bin/hours.js"),
    ({"package.json": {"bin": "src/cli.ts"}, "src/cli.ts": ""}, "src/cli.ts"),
    ({"package.json": {"bin": {"freelance-hours": "bin/freelance-hours.js"}}, "bin/freelance-hours.js": ""},
     "bin/freelance-hours.js"),
    ({"bin/hours.js": ""}, "bin/hours.js"),
], ids=["the hours entry", "a TypeScript entry", "the only entry", "no manifest"])
def test_the_hours_program_is_what_npm_link_would_install(files, expected, tmp_path, monkeypatch):
    for name, content in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(json.dumps(content) if isinstance(content, dict) else content)
    hours = _conftest("hours-cli", tmp_path, monkeypatch)

    assert hours.entry() == str((tmp_path / expected).resolve())


def test_an_hours_product_with_no_program_fails_its_tests(tmp_path, monkeypatch):
    hours = _conftest("hours-cli", tmp_path, monkeypatch)

    with pytest.raises(pytest.fail.Exception):
        hours.entry()
