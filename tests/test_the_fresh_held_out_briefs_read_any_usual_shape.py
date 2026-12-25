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

import httpx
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


class _KitchenWithoutIds:
    """A right pantry product that tells items apart as the brief does, by name and place, and gives them no id: the
    collection takes a new item (POST), a change of quantity (PUT, name and place in the body) and a delete (DELETE,
    name and place in the query); anything else is no route."""

    def __init__(self) -> None:
        self.stock: dict[tuple[str, str], int] = {}

    def milk(self) -> dict[str, int]:
        return {place: quantity for (name, place), quantity in self.stock.items() if name == "milk"}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path != "/items":
            return httpx.Response(404, json={"error": "no such route"})
        if request.method == "GET":
            return httpx.Response(200, json=[{"name": n, "quantity": q, "location": p}
                                             for (n, p), q in self.stock.items()])
        if request.method == "DELETE":
            key = (request.url.params.get("name"), request.url.params.get("location"))
            if None in key:
                return httpx.Response(400, json={"error": "name and location are required"})
            return httpx.Response(200, json={}) if self.stock.pop(key, None) is not None else httpx.Response(404, json={})
        sent = json.loads(request.content or b"{}")
        key = (sent.get("name"), sent.get("location"))
        if request.method == "POST":
            self.stock[key] = self.stock.get(key, 0) + sent["quantity"]
            return httpx.Response(201, json={"name": key[0], "quantity": self.stock[key], "location": key[1]})
        if request.method == "PUT":
            if key not in self.stock:
                return httpx.Response(404, json={"error": "item not found"})
            self.stock[key] = sent["quantity"]
            return httpx.Response(200, json={"name": key[0], "quantity": sent["quantity"], "location": key[1]})
        return httpx.Response(405, json={})


def _pantry_without_ids(tmp_path, monkeypatch):
    rig = _conftest("pantry-api", tmp_path, monkeypatch)
    kitchen = _KitchenWithoutIds()
    client = rig._Client(transport=httpx.MockTransport(kitchen), base_url="http://kitchen")
    pantry = rig.Pantry(client)
    milk = pantry.add(client, name="milk", quantity=2, location="fridge")
    pantry.add(client, name="milk", quantity=5, location="pantry")
    return rig, kitchen, client, pantry, milk


def test_a_pantry_item_with_no_id_is_found_by_its_name_and_place(tmp_path, monkeypatch):
    """A product with no ids had every item read as the first one listed (the rig compared ids, both missing)."""
    rig, _, client, pantry, _ = _pantry_without_ids(tmp_path, monkeypatch)

    found = pantry.record(client, {"name": "milk", "quantity": 5, "location": "pantry"})

    assert rig.place_of(found) == "pantry" and rig.quantity_of(found) == 5


def test_a_pantry_item_with_no_id_is_changed_by_its_name_and_place(tmp_path, monkeypatch):
    """A product addressing items by name and place was sent `/items/None` and scored low though right."""
    rig, kitchen, client, pantry, milk = _pantry_without_ids(tmp_path, monkeypatch)

    answer = pantry.set_quantity(client, milk, 1)

    assert rig.ok(answer)
    assert kitchen.milk() == {"fridge": 1, "pantry": 5}


def test_a_pantry_item_with_no_id_is_deleted_by_its_name_and_place_and_then_does_not_exist(tmp_path, monkeypatch):
    rig, kitchen, client, pantry, milk = _pantry_without_ids(tmp_path, monkeypatch)

    deleted = pantry.delete(client, milk)

    assert rig.ok(deleted) and kitchen.milk() == {"pantry": 5}
    assert rig.refused(pantry.delete(client, milk))
    assert all(rig.refused(answer) for answer in pantry.changes(client, milk, 3))


@pytest.mark.parametrize("report", [
    {"clients": {"acme": 6.75, "birchwood": 2, "cobalt": 1.75}, "total": 10.5},
    {"acme": 6.75, "birchwood": 2.0, "cobalt": 1.75, "total_hours": 10.5},
    {"report": [{"client": "acme", "minutes": 405}, {"client": "birchwood", "minutes": 120},
                {"client": "cobalt", "minutes": 105}], "grand_total": "10:30"},
    {"entries": [{"client": "acme", "hours": 2.5}, {"client": "acme", "hours": 4.25}, {"client": "birchwood", "hours": 2},
                 {"client": "cobalt", "hours": 1.75}],
     "by_client": {"acme": {"hours": 6.75}, "birchwood": {"hours": 2}, "cobalt": {"hours": 1.75}}, "total": "10h 30m"},
    {"clients": [{"client": "acme", "hoursWorked": 6.75}, {"client": "birchwood", "hoursWorked": 2},
                 {"client": "cobalt", "hoursWorked": 1.75}], "clientCount": 3, "totalHoursWorked": 10.5},
    {"by_client": {"acme": "6.75h", "birchwood": "2h", "cobalt": "1.75 hours"}, "grand_total_hours": "10.5 hrs"},
    {"report": [{"name": "acme", "worked_minutes": 405}, {"name": "birchwood", "worked_minutes": 120},
                {"name": "cobalt", "worked_minutes": 105}], "overall_minutes": 630},
    {"by_client": {"acme": 6.75, "birchwood": 2, "cobalt": 1.75}, "total_clients": 3, "grand_total_time": "10:30"},
], ids=["keyed with a total", "flat", "rows in minutes", "entries beside the totals", "keys naming hours",
        "decimal hours as text", "keys naming minutes", "a count of clients beside the total"])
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


class _ExpensesNamingTheDayItsOwnWay:
    """A product that names the day `date_spent`, takes a sent `date` for nothing and stores today's."""

    def __init__(self) -> None:
        self.rows: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path != "/expenses":
            return httpx.Response(404, json={})
        if request.method == "POST":
            sent = json.loads(request.content or b"{}")
            row = {"amount": sent.get("amount"), "category": sent.get("category"),
                   "date_spent": sent.get("date_spent", "2026-12-11"), "created_at": "2026-12-11T00:00:00Z"}
            self.rows.append(row)
            return httpx.Response(201, json=row)
        return httpx.Response(200, json=self.rows)


def test_an_expenses_product_naming_the_day_its_own_way_is_sent_the_day_under_that_name(tmp_path, monkeypatch):
    """The rig sent the day as `date`, the product stored today's, and a correct product lost two tests."""
    module = importlib.util.spec_from_file_location(
        "fresh_expenses_api", BENCHMARKS / "expenses-api" / "hidden" / "conftest.py")
    monkeypatch.setenv("PRODUCT_DIR", str(tmp_path))
    rig = importlib.util.module_from_spec(module)
    module.loader.exec_module(rig)
    client = rig._Client(transport=httpx.MockTransport(_ExpensesNamingTheDayItsOwnWay()), base_url="http://expenses")
    expenses = object.__new__(rig.Expenses)
    expenses.collection = "/expenses"

    expenses._find_the_date_field(client)
    client.post("/expenses", json={"amount": 2.5, "category": "bread", "date": "2026-11-03"})
    stored = client.get("/expenses").json()[-1]

    assert rig._date_field[0] == "date_spent" and stored["date_spent"] == "2026-11-03"


class _ExpensesRefusingFieldsItDoesNotKnow:
    """A product that names the day `spent_on` and refuses any body with a field it does not know (422)."""

    def __init__(self) -> None:
        self.rows: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path != "/expenses":
            return httpx.Response(404, json={})
        if request.method == "POST":
            sent = json.loads(request.content or b"{}")
            if set(sent) - {"amount", "category", "spent_on", "note"}:
                return httpx.Response(422, json={"detail": "extra fields not permitted"})
            self.rows.append({"id": len(self.rows) + 1, **sent})
            return httpx.Response(201, json=self.rows[-1])
        return httpx.Response(200, json=self.rows)


def test_an_expenses_product_refusing_a_field_it_does_not_know_is_still_found(tmp_path, monkeypatch):
    """The probe always sent the day as `date`; a product naming it `spent_on` and refusing unknown fields answered
    422 to every probe, so a product whose own suite passed was scored 0 as a rig miss."""
    module = importlib.util.spec_from_file_location(
        "fresh_expenses_api_strict", BENCHMARKS / "expenses-api" / "hidden" / "conftest.py")
    monkeypatch.setenv("PRODUCT_DIR", str(tmp_path))
    rig = importlib.util.module_from_spec(module)
    module.loader.exec_module(rig)
    client = rig._Client(transport=httpx.MockTransport(_ExpensesRefusingFieldsItDoesNotKnow()), base_url="http://e")
    expenses = object.__new__(rig.Expenses)
    expenses.probe_category = "probeabc"

    assert expenses._find_the_collection(client) == "/expenses"


@pytest.mark.parametrize("rig_set", ["quality", "capability"])
def test_the_expenses_rig_reads_the_product_alike_in_every_set(rig_set):
    hidden = BENCHMARKS / "expenses-api" / "hidden" / "conftest.py"

    assert (BENCHMARKS / "expenses-api" / rig_set / "conftest.py").read_bytes() == hidden.read_bytes()


def test_a_pantry_that_lists_one_place_right_under_the_collection_is_found(tmp_path, monkeypatch):
    rig = _conftest("pantry-api", tmp_path, monkeypatch)
    stock: list[dict] = []

    def kitchen(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/items":
            stock.append({"id": len(stock) + 1, **json.loads(request.content)})
            return httpx.Response(201, json=stock[-1])
        under = request.url.path.removeprefix("/items/")
        if request.method == "GET" and under in ("fridge", "freezer", "pantry"):
            return httpx.Response(200, json=[item for item in stock if item["location"] == under])
        if request.method == "GET" and request.url.path == "/items":
            return httpx.Response(200, json=stock)
        return httpx.Response(404, json={"error": "no such route"})

    client = rig._Client(transport=httpx.MockTransport(kitchen), base_url="http://kitchen")
    pantry = rig.Pantry(client)
    pantry.add(client, name="peas", quantity=1, location="freezer")

    assert "peas" in rig.names_in(pantry.in_place(client, "freezer"))
    assert "peas" not in rig.names_in(pantry.in_place(client, "fridge"))


class _KitchenWithOnePutRoute:
    """A right pantry product whose one change route is a PUT of the new quantity alone: a body with any other field is
    refused, and there is no PATCH. It scored 7 of 10 on a run that was right: the rig sent the whole item."""

    def __init__(self) -> None:
        self.items = {1: {"id": 1, "name": "milk", "quantity": 4, "location": "fridge"}}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/items" and request.method == "GET":
            return httpx.Response(200, json=list(self.items.values()))
        if path == "/items" and request.method == "POST":
            made = {"id": len(self.items) + 1, **json.loads(request.content or b"{}")}
            self.items[made["id"]] = made
            return httpx.Response(201, json=made)
        if path == "/items/1" and request.method == "PUT":
            sent = json.loads(request.content or b"{}")
            if set(sent) != {"quantity"}:
                return httpx.Response(400, json={"error": {"code": "invalid_input", "message": "only quantity"}})
            self.items[1]["quantity"] = sent["quantity"]
            return httpx.Response(200, json=self.items[1])
        return httpx.Response(405 if path == "/items/1" else 404, json={})


def test_a_pantry_whose_one_change_route_is_a_put_of_the_quantity_alone_is_changed(tmp_path, monkeypatch):
    rig = _conftest("pantry-api", tmp_path, monkeypatch)
    kitchen = _KitchenWithOnePutRoute()
    client = rig._Client(transport=httpx.MockTransport(kitchen), base_url="http://kitchen")
    pantry = rig.Pantry(client)

    answer = pantry.set_quantity(client, dict(kitchen.items[1]), 2)

    assert rig.ok(answer)
    assert kitchen.items[1]["quantity"] == 2
