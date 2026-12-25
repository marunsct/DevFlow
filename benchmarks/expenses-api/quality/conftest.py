"""Starts the product and finds its routes: the brief is a customer's, and names no route, field spelling or status code.

The product is started the way the harness starts every service it builds (its environment contract): `sh start.sh`
in the project directory with `PORT`, `HOST` and `DATA_DIR` set. It is ready when it answers HTTP at all.

What the brief leaves open is discovered, never assumed:
- the collection of expenses: the first of the usual spellings (`/expenses`, `/api/expenses`, ...) that takes a new
  expense and lists it afterwards, else a path with "expense" in the product's own OpenAPI document;
- one expense: the collection's path and the expense's id, the REST convention;
- a fix: PATCH with the changed amount, else PUT with the whole expense;
- the totals per category: the first of the usual paths, or a GET path of the OpenAPI document that names totals, a
  summary, categories, statistics or a report, whose answer holds the probe expense's category with its amount, in any
  of the usual shapes (`{category: total}`, `[{"category": c, "total": t}]`, either inside a wrapper object);
- an amount or a total in euros, or in cents where its key says so (`amount_cents`, `total_cents`, `cents`, or a
  wrapper such as `totals_cents`): the brief says "euros with cents" and fixes no unit for the answer, so a value is
  read as cents only when its own key names cents, and must still equal the expected euros;
- a refusal or a "does not exist" is any 4xx answer; a success is any 2xx answer.
Field names are the brief's own words: `amount`, `category`, `date`, `note`.
"""

from __future__ import annotations

import os
import socket
import subprocess
import tempfile
import time
import re
import uuid
from pathlib import Path

import httpx
import pytest

PRODUCT = Path(os.environ["PRODUCT_DIR"])

COLLECTIONS = ("/expenses", "/api/expenses", "/api/v1/expenses", "/v1/expenses", "/expense", "/api/expense")
TOTALS_UNDER_THE_COLLECTION = ("/totals", "/summary", "/totals-by-category", "/totals/categories", "/by-category",
                               "/categories/totals", "/categories", "/stats", "/report", "/summary/categories")
TOTALS_AT_THE_ROOT = ("/totals", "/summary", "/categories/totals", "/totals/categories", "/totals-by-category",
                      "/categories", "/stats", "/report", "/reports/categories", "/summary/categories",
                      "/api/totals", "/api/summary", "/api/categories/totals", "/api/totals/categories",
                      "/api/categories", "/api/stats", "/api/report", "/api/reports/categories")
_NAME_KEYS = ("category", "name", "key", "label")
_TOTAL_KEYS = ("total", "sum", "amount", "total_amount", "totalamount", "amount_total", "spent", "value")
_AMOUNT_KEYS = ("amount",)


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Service:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.port = _free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.process = None

    def start(self) -> None:
        if not (PRODUCT / "start.sh").is_file():
            pytest.fail("the product has no start.sh to start the service with")
        env = {**os.environ, "PORT": str(self.port), "HOST": "127.0.0.1", "DATA_DIR": str(self.data_dir)}
        # Kept in a file: a pipe nothing reads stops a service once it has logged about 64 KB.
        self.log = tempfile.TemporaryFile()
        self.process = subprocess.Popen(
            ["sh", "start.sh"], cwd=PRODUCT, env=env,
            stdout=self.log, stderr=subprocess.STDOUT, start_new_session=True,
        )
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            try:
                httpx.get(f"{self.url}/", timeout=1)
                return
            except httpx.HTTPError:
                pass
            if self.process.poll() is not None:
                break
            time.sleep(0.3)
        output = self.log.seek(0) or self.log.read().decode(errors="replace") if self.process.poll() is not None else ""
        self.stop()
        pytest.fail(f"The service did not start with start.sh: {output[-1500:]}")

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            os.killpg(self.process.pid, 15)
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, 9)

    def restart(self) -> None:
        self.stop()
        self.start()


def ok(answer: httpx.Response) -> bool:
    return 200 <= answer.status_code < 300


def refused(answer: httpx.Response) -> bool:
    return 400 <= answer.status_code < 500


def number(value) -> float | None:
    """A JSON number, or a string holding one (a decimal amount may be sent as a string); None otherwise."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def names_cents(key) -> bool:
    """A key that says its number is in cents: `cents`, `total_cents`, `amountCents`, `amount_in_cents`."""
    return str(key).lower().replace("-", "_").endswith("cents")


def _cents_spellings(keys) -> list[str]:
    return [f"{k}{joint}cents" for k in keys for joint in ("_", "", "_in_")] + ["cents"]


def euros(key, value, in_cents: bool = False) -> float | None:
    """A number under `key` in euros: as given, or divided by 100 when the key (or its wrapper) says cents."""
    found = number(value)
    return None if found is None else found / 100 if in_cents or names_cents(key) else found


def _read(row: dict, keys, in_cents: bool = False) -> float | None:
    """The first of `keys`, else of their cents spellings, that holds a number, in euros."""
    lowered = {str(k).lower(): v for k, v in row.items()}
    for key in (*keys, *_cents_spellings(keys)):
        if key in lowered and number(lowered[key]) is not None:
            return euros(key, lowered[key], in_cents)
    return None


def amount_of(record) -> float | None:
    """An expense's amount in euros: `amount`, or `amount_cents` (or `cents`) divided by 100."""
    return _read(record, _AMOUNT_KEYS) if isinstance(record, dict) else None


def same(text, other) -> bool:
    """Two category names alike, ignoring case: whether the product folds case is left open by the brief."""
    return isinstance(text, str) and isinstance(other, str) and text.strip().lower() == other.strip().lower()


def records_of(data) -> list[dict]:
    """The expenses of a listing: a JSON array, or the first array of objects inside a wrapper object."""
    if isinstance(data, list):
        return [r for r in data if isinstance(r, dict)]
    if isinstance(data, dict):
        for value in data.values():
            if isinstance(value, list) and all(isinstance(r, dict) for r in value):
                return value
    return []


def id_of(record: dict):
    if "id" in record:
        return record["id"]
    return next((v for k, v in record.items() if k.lower().endswith("id") and isinstance(v, (int, str))), None)


def _total_in(row: dict, in_cents: bool = False) -> float | None:
    found = _read(row, _TOTAL_KEYS, in_cents)
    if found is not None:
        return found
    numeric = [euros(k, v, in_cents) for k, v in row.items() if isinstance(v, (int, float)) and number(v) is not None
               and str(k).lower() not in {"count", "n", "expenses", "items"}]
    return numeric[0] if len(numeric) == 1 else None


def totals_from(data, in_cents: bool = False) -> dict[str, float]:
    """Category (in lower case) -> total in euros from an answer of any of the usual shapes; {} when it holds none.
    `in_cents`: the answer sits under a key that names cents (`{"totals_cents": {...}}`)."""
    if isinstance(data, dict) and data:
        if all(number(v) is not None for v in data.values()):
            return {str(k).lower(): euros("", v, in_cents) for k, v in data.items()}
        if all(isinstance(v, dict) for v in data.values()):
            found = {str(k).lower(): _total_in(v, in_cents) for k, v in data.items()}
            if all(v is not None for v in found.values()):
                return found
        for key, value in data.items():
            if isinstance(value, (dict, list)):
                found = totals_from(value, in_cents or names_cents(key))
                if found:
                    return found
        return {}
    if isinstance(data, list) and data:
        found = {}
        for row in data:
            if not isinstance(row, dict):
                return {}
            lowered = {str(k).lower(): v for k, v in row.items()}
            name = next((lowered[k] for k in _NAME_KEYS if isinstance(lowered.get(k), str)), None)
            if name is None:
                name = next((v for v in row.values() if isinstance(v, str)), None)
            total = _total_in(row, in_cents)
            if name is None or total is None:
                return {}
            found[name.lower()] = total
        return found
    return {}


def _openapi_paths(client: httpx.Client) -> list[str]:
    for path in ("/openapi.json", "/api/openapi.json", "/docs/openapi.json", "/swagger.json", "/api-docs"):
        try:
            answer = client.get(path)
            paths = answer.json().get("paths") if ok(answer) else None
        except (ValueError, AttributeError, httpx.HTTPError):
            paths = None
        if isinstance(paths, dict):
            return [p for p, ops in paths.items() if isinstance(ops, dict)]
    return []


DATE_FIELDS = ("date", "spent_on", "spent_at", "spent", "expense_date", "day", "on", "when", "dated")
_date_field = ["date"]  # the spelling the product takes for the day an expense was spent, found by the first probe


class _Client(httpx.Client):
    """Sends the brief's word `date` under the spelling the product's own interface uses."""

    def request(self, method, url, **kwargs):
        body = kwargs.get("json")
        if isinstance(body, dict) and "date" in body and _date_field[0] != "date":
            kwargs["json"] = {(_date_field[0] if k == "date" else k): v for k, v in body.items()}
        return super().request(method, url, **kwargs)


class Expenses:
    """The product's routes, found once per session from the probe expense."""

    def __init__(self, client: httpx.Client) -> None:
        self.probe_category = f"probe{uuid.uuid4().hex[:8]}"
        self.collection = self._find_the_collection(client)
        self._find_the_date_field(client)
        self.totals = self._find_the_totals(client)

    def _lists(self, client: httpx.Client, path: str) -> bool:
        try:
            answer = client.get(path)
            return ok(answer) and any(same(r.get("category"), self.probe_category) for r in records_of(answer.json()))
        except (ValueError, httpx.HTTPError):
            return False

    def _probes(self):
        """The probe expense with its day under each usual spelling, then with no day (the brief makes it optional):
        a product that refuses a field it does not know takes only the spelling of its own interface."""
        base = {"amount": 7.25, "category": self.probe_category, "note": "probe"}
        for field in DATE_FIELDS:
            yield {**base, field: "2026-11-03"}
        yield base

    def _find_the_collection(self, client: httpx.Client) -> str:
        tried = list(COLLECTIONS)
        tried += [p for p in _openapi_paths(client) if "expense" in p.lower() and "{" not in p and p not in tried]
        for path in tried:
            made = None
            for probe in self._probes():
                try:
                    made = client.post(path, json=probe)
                except httpx.HTTPError:
                    made = None
                    break
                if ok(made) or made.status_code in (404, 405):
                    break
            if made is not None and ok(made) and self._lists(client, path):
                return path
        pytest.fail(f"no collection of expenses found: none of {tried} took an expense and listed it")

    def _find_the_date_field(self, client: httpx.Client) -> None:
        """The first usual spelling under which a posted day comes back on the record."""
        for field in DATE_FIELDS:
            _date_field[0] = field
            mine = f"datekey{uuid.uuid4().hex[:8]}"
            try:
                client.post(self.collection, json={"amount": 1.0, "category": mine, "date": "2026-11-03"})
                rows = records_of(client.get(self.collection).json())
            except (ValueError, httpx.HTTPError):
                continue
            row = next((r for r in rows if same(r.get("category"), mine)), None)
            if row is not None and any(isinstance(v, str) and v.startswith("2026-11-03") for v in row.values()):
                return
        for field in self._the_record_s_own_date_keys(client):
            _date_field[0] = field
            mine = f"datekey{uuid.uuid4().hex[:8]}"
            try:
                client.post(self.collection, json={"amount": 1.0, "category": mine, "date": "2026-11-03"})
                rows = records_of(client.get(self.collection).json())
            except (ValueError, httpx.HTTPError):
                continue
            row = next((r for r in rows if same(r.get("category"), mine)), None)
            if row is not None and str(row.get(field) or "").startswith("2026-11-03"):
                return
        _date_field[0] = "date"

    def _the_record_s_own_date_keys(self, client: httpx.Client) -> list[str]:
        """Keys of a stored record that hold a day and are named like one: the product's own spelling, for a product
        that names the day in a way no usual list has (it took the sent `date` for nothing and stored today's)."""
        _date_field[0] = "date"
        mine = f"datekey{uuid.uuid4().hex[:8]}"
        try:
            client.post(self.collection, json={"amount": 1.0, "category": mine})
            rows = records_of(client.get(self.collection).json())
        except (ValueError, httpx.HTTPError):
            return []
        row = next((r for r in rows if same(r.get("category"), mine)), None)
        if row is None:
            return []
        named_like_a_day = re.compile(r"(?i)(date|day|spent|when|(^|_)on$)")
        not_a_day_spent = re.compile(r"(?i)(creat|updat|record|add|insert|modif|stamp|_at$)")
        return [k for k, v in row.items()
                if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", v)
                and named_like_a_day.search(k) and not not_a_day_spent.search(k)]

    def _find_the_totals(self, client: httpx.Client) -> str:
        tried = [self.collection + p for p in TOTALS_UNDER_THE_COLLECTION] + list(TOTALS_AT_THE_ROOT)
        tried += [p for p in _openapi_paths(client)
                  if "{" not in p and p not in tried
                  and any(w in p.lower() for w in ("total", "summary", "categor", "stat", "report"))]
        for path in tried:
            try:
                answer = client.get(path)
                totals = totals_from(answer.json()) if ok(answer) else {}
            except (ValueError, httpx.HTTPError):
                continue
            if abs((totals.get(self.probe_category) or 0) - 7.25) < 0.005:
                return path
        pytest.fail(f"no totals per category found: none of {tried} gave the probe category its total")

    # What every test does, through the routes found.

    def item(self, record) -> str:
        key = id_of(record) if isinstance(record, dict) else record
        return f"{self.collection}/{key}"

    def listed(self, client: httpx.Client) -> list[dict]:
        answer = client.get(self.collection)
        assert ok(answer), answer.text
        return records_of(answer.json())

    def add(self, client: httpx.Client, **fields) -> dict:
        """Adds an expense and gives it as stored: the answer when it is the expense, else the listed one."""
        made = client.post(self.collection, json=fields)
        assert ok(made), f"{made.status_code} {made.text[:300]}"
        try:
            body = made.json()
        except ValueError:
            body = None
        if isinstance(body, dict) and id_of(body) is not None and amount_of(body) is not None:
            return body
        if isinstance(body, dict):
            inner = next((v for v in body.values() if isinstance(v, dict) and id_of(v) is not None), None)
            if inner is not None:
                return inner
        match = [r for r in self.listed(client) if same(r.get("category"), fields.get("category"))
                 and abs((amount_of(r) or 0) - (number(fields.get("amount")) or 0)) < 0.005]
        assert match, "the expense added is not in the list"
        return match[-1]

    def fix_amount(self, client: httpx.Client, record: dict, amount: float) -> httpx.Response:
        """A fix of the amount: PATCH with the amount alone, else PUT with the whole expense."""
        patched = client.patch(self.item(record), json={"amount": amount})
        if ok(patched):
            return patched
        whole = {k: v for k, v in record.items() if k in ("category", "note", *DATE_FIELDS)}
        return client.put(self.item(record), json={**whole, "amount": amount})

    def totals_now(self, client: httpx.Client) -> dict[str, float]:
        answer = client.get(self.totals)
        assert ok(answer), answer.text
        return totals_from(answer.json())


@pytest.fixture(scope="session")
def service(tmp_path_factory):
    running = Service(tmp_path_factory.mktemp("expenses-data"))
    running.start()
    yield running
    running.stop()


@pytest.fixture(scope="session")
def expenses(service):
    with _Client(base_url=service.url, timeout=10, follow_redirects=True) as client:
        return Expenses(client)


@pytest.fixture
def api(service):
    with _Client(base_url=service.url, timeout=10, follow_redirects=True) as client:
        yield client


def category() -> str:
    """A category of this test's own, in lower case: whether the product folds case is the brief's open question."""
    return f"cat{uuid.uuid4().hex[:8]}"
