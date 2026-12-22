"""Starts the product and finds its routes: the brief is a customer's, and names no route, field spelling or status code.

The product is started the way the harness starts every service it builds (its environment contract): `sh start.sh`
in the project directory with `PORT`, `HOST` and `DATA_DIR` set. It is ready when it answers HTTP at all.

What the brief leaves open is discovered, never assumed, each part the first time a test needs it:
- the collection of items: the first of the usual spellings (`/items`, `/api/items`, `/stock`, ...) that takes a new
  item and lists it afterwards, else a path of the product's own OpenAPI document naming items, stock or the pantry;
- one item: the collection's path and the item's id, the REST convention, when the product's records carry an id;
  else the item is its name and place, as the brief tells items apart ("the same name in two places is two items"),
  and the way to change or delete one is the first of the usual forms (on the collection with the name and place in
  the JSON body, else in the query; `{collection}/{name}?location=`; `{collection}/{place}/{name}`) that changes or
  deletes a probe item and leaves its namesake in another place alone;
- a change of quantity, for an item with an id: PATCH with the quantity alone, else PUT with the whole item;
- what is in one place: a query parameter (`?location=freezer`, `?place=`, ...) or a path naming the place, whichever
  lists an item kept there and leaves out one kept elsewhere;
- the shopping list: a query parameter (`?out_of_stock=true`, `?quantity=0`, ...) or a path (`/shopping-list`, ...),
  whichever lists an item at quantity 0 and leaves out one that is not;
- the summary: the first usual path (or a GET path of the OpenAPI document naming a summary, statistics, a report or
  the places) whose answer gives, for a place, how many things are kept there and how many have run out, in any of
  the usual shapes (`{place: {...}}`, `[{"location": place, ...}]`, either inside a wrapper; counts or lists);
- the best-before date's field: the brief names it in words only, so the usual spellings are tried in turn;
- a refusal or a "does not exist" is any 4xx answer; a success is any 2xx answer.
Other field names are the brief's own words: `name`, `quantity`, `location`; the places are `fridge`, `freezer` and
`pantry`.
"""

from __future__ import annotations

import os
import re
import socket
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from urllib.parse import quote

import httpx
import pytest

PRODUCT = Path(os.environ["PRODUCT_DIR"])

PLACES = ("fridge", "freezer", "pantry")
COLLECTIONS = ("/items", "/api/items", "/api/v1/items", "/v1/items", "/stock", "/api/stock", "/pantry", "/api/pantry",
               "/inventory", "/api/inventory", "/food", "/api/food", "/products", "/api/products", "/item", "/api/item")
_COLLECTION_WORDS = ("item", "stock", "pantry", "inventory", "food", "product")
IN_ONE_PLACE_QUERIES = ("location", "place", "where", "storage", "loc", "in")
IN_ONE_PLACE_PATHS = ("{collection}/{place}", "{collection}/location/{place}", "{collection}/locations/{place}", "{collection}/by-location/{place}",
                      "/locations/{place}/items", "/locations/{place}", "/location/{place}", "/places/{place}",
                      "/api/locations/{place}/items", "/api/locations/{place}", "/{place}", "/api/{place}")
SHOPPING_QUERIES = ("out_of_stock=true", "outOfStock=true", "run_out=true", "runout=true", "ran_out=true", "empty=true",
                    "out=true", "quantity=0", "in_stock=false", "inStock=false", "available=false", "status=out",
                    "status=out_of_stock", "status=run_out", "shopping=true", "shopping_list=true")
SHOPPING_PATHS = ("/shopping-list", "/shopping_list", "/shoppinglist", "/shopping", "/out-of-stock", "/out_of_stock",
                  "/run-out", "/runout", "/empty", "/out")
_SHOPPING_WORDS = ("shop", "out", "empty", "run", "buy")
SUMMARY_PATHS = ("/summary", "/stats", "/statistics", "/overview", "/report", "/totals", "/locations", "/places",
                 "/locations/summary", "/summary/locations", "/by-location")
_SUMMARY_WORDS = ("summar", "stat", "overview", "report", "total", "location", "place")
BEST_BEFORE_KEYS = ("best_before", "bestBefore", "best_before_date", "bestBeforeDate", "best-before", "bestbefore",
                    "expiry", "expiry_date", "expiryDate", "expires", "expires_on", "expiration", "expiration_date",
                    "expirationDate", "use_by", "date")
BY_NAME_SHAPES = ("body", "query", "query alone", "name", "place/name")  # see Pantry._by_name
_NAME_KEYS = ("name", "item", "itemname", "title", "product")
_PLACE_KEYS = ("location", "place", "where", "storage", "name", "key", "label")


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
        # The product's output goes to a file, never a pipe nobody reads: a service that logs a line or a traceback per
        # request filled the pipe and stopped answering after a few requests, which measured the rig, not the product.
        self.output = tempfile.TemporaryFile()
        self.process = subprocess.Popen(
            ["sh", "start.sh"], cwd=PRODUCT, env=env,
            stdout=self.output, stderr=subprocess.STDOUT, start_new_session=True,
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
        self.output.seek(0)
        output = self.output.read().decode(errors="replace") if self.process.poll() is not None else ""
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


def norm(key) -> str:
    return re.sub(r"[^a-z0-9]", "", str(key).lower())


def number(value) -> float | None:
    """A JSON number, or a string holding one; None otherwise."""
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


def body(answer: httpx.Response):
    try:
        return answer.json()
    except ValueError:
        return None


def records_of(data) -> list[dict]:
    """The items of a listing: a JSON array, or the first array of objects inside a wrapper object."""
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


def identity_of(record: dict) -> tuple:
    """What tells an item apart: its id when the product gives one, else its name and place (the brief's own rule)."""
    key = id_of(record)
    return ("id", key) if key is not None else ("name", name_of(record), place_of(record))


def name_of(record: dict):
    lowered = {norm(k): v for k, v in record.items()}
    return next((lowered[k] for k in _NAME_KEYS if isinstance(lowered.get(k), str)), None)


def quantity_of(record: dict) -> float | None:
    lowered = {norm(k): v for k, v in record.items()}
    return next((number(lowered[k]) for k in ("quantity", "qty", "count", "amount") if number(lowered.get(k)) is not None),
                None)


def place_of(record: dict):
    lowered = {norm(k): v for k, v in record.items()}
    return next((lowered[k].lower() for k in ("location", "place", "where", "storage")
                 if isinstance(lowered.get(k), str)), None)


def names_in(data, depth: int = 0) -> set[str]:
    """Every item name an answer holds: records' names, or plain strings of a list, at any depth."""
    if depth > 6:
        return set()
    found: set[str] = set()
    if isinstance(data, dict):
        name = name_of(data)
        if name is not None:
            found.add(name)
        for value in data.values():
            if isinstance(value, (dict, list)):
                found |= names_in(value, depth + 1)
    elif isinstance(data, list):
        for value in data:
            if isinstance(value, str):
                found.add(value)
            elif isinstance(value, (dict, list)):
                found |= names_in(value, depth + 1)
    return found


def _a_count(value) -> float | None:
    if isinstance(value, list):
        return float(len(value))
    return number(value)


def _ran_out(key: str) -> bool:
    return key.startswith("out") or any(w in key for w in ("runout", "ranout", "outof", "empty", "zero", "depleted",
                                                           "finished", "shopping", "missing", "tobuy", "nostock"))


def _kept(key: str) -> bool:
    return key in ("items", "count", "total", "n", "things", "products", "entries", "kept", "number", "different") or any(
        w in key for w in ("item", "count", "total", "distinct", "different", "unique", "thing", "product", "kept"))


def _counts_in(row: dict) -> dict | None:
    """{"kept": n, "out": m} from one place's part of a summary; None when it has no count of what is kept there."""
    kept = out = None
    for key, value in row.items():
        k = norm(key)
        if any(w in k for w in ("quantit", "qty", "unit", "amount")) or k in ("location", "place", "name"):
            continue
        count = _a_count(value)
        if count is None:
            continue
        if _ran_out(k):
            out = count if out is None else out
        elif _kept(k):
            kept = count if kept is None else kept
    return None if kept is None else {"kept": kept, "out": out or 0.0}


def summary_from(data, depth: int = 0) -> dict[str, dict]:
    """Place -> {"kept": n, "out": m} from an answer of any of the usual shapes; {} when it holds none."""
    if depth > 6:
        return {}
    if isinstance(data, dict) and data:
        places = {k: v for k, v in data.items() if isinstance(k, str) and k.lower() in PLACES and isinstance(v, dict)}
        if places:
            found = {k.lower(): _counts_in(v) for k, v in places.items()}
            found = {k: v for k, v in found.items() if v is not None}
            if found:
                return found
        # Two maps side by side: `{"items_per_location": {place: n}, "run_out_per_location": {place: m}}`.
        per_place = {norm(k): {p.lower(): _a_count(c) for p, c in v.items() if isinstance(p, str) and p.lower() in PLACES}
                     for k, v in data.items() if isinstance(v, dict)}
        per_place = {k: v for k, v in per_place.items() if v and all(c is not None for c in v.values())}
        kept = next((v for k, v in per_place.items() if not _ran_out(k) and _kept(k)), None)
        if kept:
            out = next((v for k, v in per_place.items() if _ran_out(k)), {})
            return {p: {"kept": n, "out": out.get(p) or 0.0} for p, n in kept.items()}
        for value in data.values():
            if isinstance(value, (dict, list)):
                found = summary_from(value, depth + 1)
                if found:
                    return found
        return {}
    if isinstance(data, list) and data:
        found = {}
        for row in data:
            if not isinstance(row, dict):
                continue
            lowered = {norm(k): v for k, v in row.items()}
            place = next((lowered[k].lower() for k in _PLACE_KEYS
                          if isinstance(lowered.get(k), str) and lowered[k].lower() in PLACES), None)
            counts = _counts_in(row) if place else None
            if counts is not None:
                found[place] = counts
        if found:
            return found
        for value in data:
            if isinstance(value, (dict, list)):
                found = summary_from(value, depth + 1)
                if found:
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


def thing() -> str:
    """A name of this test's own, in lower case."""
    return f"thing{uuid.uuid4().hex[:8]}"


PLACE_FIELDS = ("location", "place", "where", "storage")
_place_field = ["location"]  # the spelling the product takes for where an item is kept, found by the first probe


class _Client(httpx.Client):
    """Sends the brief's word `location` under the spelling the product's own interface uses."""

    def request(self, method, url, **kwargs):
        body = kwargs.get("json")
        if isinstance(body, dict) and "location" in body and _place_field[0] != "location":
            body = {(_place_field[0] if k == "location" else k): v for k, v in body.items()}
            kwargs["json"] = body
        return super().request(method, url, **kwargs)


class Pantry:
    """The product's routes, each found the first time a test needs it."""

    def __init__(self, client: httpx.Client) -> None:
        self._client = client
        self._found: dict[str, object] = {}
        self._failed: dict[str, str] = {}

    def _once(self, part: str, find):
        if part in self._failed:
            pytest.fail(self._failed[part])
        if part not in self._found:
            try:
                self._found[part] = find(self._client)
            except pytest.fail.Exception as failure:
                self._failed[part] = str(failure)
                raise
        return self._found[part]

    @property
    def collection(self) -> str:
        return self._once("collection", self._find_the_collection)

    @property
    def best_before_key(self) -> str:
        return self._once("best_before", self._find_the_best_before_key)

    def _lists(self, client: httpx.Client, path: str, name: str) -> bool:
        try:
            answer = client.get(path)
            return ok(answer) and any(name_of(r) == name for r in records_of(answer.json()))
        except (ValueError, httpx.HTTPError):
            return False

    def _find_the_collection(self, client: httpx.Client) -> str:
        tried = list(COLLECTIONS)
        tried += [p for p in _openapi_paths(client)
                  if any(w in p.lower() for w in _COLLECTION_WORDS) and "{" not in p and p not in tried]
        for path in tried:
            for field in PLACE_FIELDS:
                _place_field[0] = field
                probe = {"name": thing(), "quantity": 2, "location": "pantry"}
                try:
                    made = client.post(path, json=probe)
                except httpx.HTTPError:
                    break
                if ok(made) and self._lists(client, path, probe["name"]):
                    return path
        _place_field[0] = "location"
        pytest.fail(f"no collection of items found: none of {tried} took an item and listed it")

    def _find_the_best_before_key(self, client: httpx.Client) -> str:
        for key in BEST_BEFORE_KEYS:
            name = thing()
            try:
                made = client.post(self.collection, json={"name": name, "quantity": 1, "location": "pantry",
                                                          key: "2031-05-17"})
            except httpx.HTTPError:
                continue
            if not ok(made):
                continue
            record = next((r for r in self.listed(client) if name_of(r) == name), None)
            if record is not None and any(isinstance(v, str) and v.startswith("2031-05-17") for v in record.values()):
                return key
        pytest.fail(f"no field for the best-before date found: none of {BEST_BEFORE_KEYS} was kept")

    def _a_pair(self, client: httpx.Client, here: dict, there: dict) -> tuple[str, str]:
        mine, other = self.add(client, **here), self.add(client, **there)
        return name_of(mine), name_of(other)

    def _first_that_lists(self, client: httpx.Client, candidates: list[str], wanted: str, unwanted: str) -> str | None:
        for path in candidates:
            try:
                answer = client.get(path)
            except httpx.HTTPError:
                continue
            names = names_in(body(answer)) if ok(answer) else set()
            if wanted in names and unwanted not in names:
                return path
        return None

    def in_place(self, client: httpx.Client, place: str):
        """What is kept in one place, through the query or path found for it."""
        def find(client_: httpx.Client) -> str:
            freezer, pantry = self._a_pair(client_, {"name": thing(), "quantity": 1, "location": "freezer"},
                                           {"name": thing(), "quantity": 1, "location": "pantry"})
            candidates = [f"{self.collection}?{q}={{place}}" for q in IN_ONE_PLACE_QUERIES]
            candidates += [t.replace("{collection}", self.collection) for t in IN_ONE_PLACE_PATHS]
            found = self._first_that_lists(client_, [c.format(place="freezer") for c in candidates], freezer, pantry)
            if found is None:
                pytest.fail(f"no way to list one place found: none of {candidates} listed a freezer item alone")
            return candidates[[c.format(place="freezer") for c in candidates].index(found)]
        answer = client.get(self._once("in_place", find).format(place=place))
        assert ok(answer), answer.text
        return body(answer)

    def shopping_list(self, client: httpx.Client):
        """The items run out of, through the query or path found for them."""
        def find(client_: httpx.Client) -> str:
            gone, kept = self._a_pair(client_, {"name": thing(), "quantity": 0, "location": "fridge"},
                                      {"name": thing(), "quantity": 3, "location": "fridge"})
            candidates = [f"{self.collection}?{q}" for q in SHOPPING_QUERIES]
            candidates += [self.collection + p for p in SHOPPING_PATHS] + list(SHOPPING_PATHS)
            candidates += ["/api" + p for p in SHOPPING_PATHS]
            candidates += [p for p in _openapi_paths(client_) if "{" not in p and p not in candidates
                           and any(w in p.lower() for w in _SHOPPING_WORDS)]
            found = self._first_that_lists(client_, candidates, gone, kept)
            if found is None:
                pytest.fail(f"no shopping list found: none of {candidates} listed an item at 0 alone")
            return found
        answer = client.get(self._once("shopping", find))
        assert ok(answer), answer.text
        return body(answer)

    def summary(self, client: httpx.Client) -> dict[str, dict]:
        """Place -> {"kept": n, "out": m}, through the summary found; a place it leaves out counts 0 and 0."""
        def find(client_: httpx.Client) -> str:
            self.add(client_, name=thing(), quantity=0, location="fridge")
            self.add(client_, name=thing(), quantity=4, location="freezer")
            tried = [self.collection + p for p in SUMMARY_PATHS] + list(SUMMARY_PATHS)
            tried += ["/api" + p for p in SUMMARY_PATHS]
            tried += [p for p in _openapi_paths(client_) if "{" not in p and p not in tried
                      and any(w in p.lower() for w in _SUMMARY_WORDS)]
            for path in tried:
                try:
                    answer = client_.get(path)
                except httpx.HTTPError:
                    continue
                found = summary_from(body(answer)) if ok(answer) else {}
                fridge, freezer = found.get("fridge"), found.get("freezer")
                if fridge and freezer and fridge["kept"] >= 1 and fridge["out"] >= 1 and freezer["kept"] >= 1:
                    return path
            pytest.fail(f"no summary per place found: none of {tried} counted the things kept and run out of")
        answer = client.get(self._once("summary", find))
        assert ok(answer), answer.text
        found = summary_from(body(answer))
        return {place: found.get(place) or {"kept": 0.0, "out": 0.0} for place in PLACES}

    # What every test does, through the routes found.

    def item(self, record) -> str:
        """The path of an item with an id."""
        key = id_of(record) if isinstance(record, dict) else record
        return f"{self.collection}/{key}"

    # An item with no id is its name and place: the forms below are the usual ways a product takes them.

    def _by_name(self, client: httpx.Client, method: str, shape: str, record: dict, quantity=None) -> httpx.Response:
        name, place = name_of(record), place_of(record)
        key, query = {"name": name, "location": place}, {"name": name, _place_field[0]: place}
        change = {} if quantity is None else {"quantity": quantity}
        if shape == "body":
            return client.request(method, self.collection, json={**key, **change})
        if shape == "query":
            return client.request(method, self.collection, params=query, json=change or None)
        if shape == "query alone":
            return client.request(method, self.collection, params={**query, **change})
        if shape == "name":
            return client.request(method, f"{self.collection}/{quote(name, safe='')}", params={_place_field[0]: place},
                                  json={**key, **change} if change else None)
        return client.request(method, f"{self.collection}/{quote(place, safe='')}/{quote(name, safe='')}",
                              json=change or None)

    def _namesakes(self, client: httpx.Client, name: str, quantity: int) -> dict[str, dict]:
        """A probe item of one name in the fridge and in the pantry, each added again when a try took it away."""
        there = {place_of(r): r for r in self.named(client, name)}
        for place in ("fridge", "pantry"):
            if place not in there:
                there[place] = self.add(client, name=name, quantity=quantity, location=place)
        return there

    def _find_the_change_by_name(self, client: httpx.Client) -> tuple[str, str]:
        name, tried = thing(), []
        for shape in BY_NAME_SHAPES:
            for method in ("PUT", "PATCH"):
                before = self._namesakes(client, name, 5)
                wanted = 10 + len(tried)
                tried.append(f"{method} {shape}")
                try:
                    answer = self._by_name(client, method, shape, before["fridge"], wanted)
                except httpx.HTTPError:
                    continue
                after = self.named(client, name)
                there = {place_of(r): quantity_of(r) for r in after}
                if ok(answer) and len(after) == 2 and there == {"fridge": wanted,
                                                                  "pantry": quantity_of(before["pantry"])}:
                    try:  # the probe leaves nothing behind for a summary read after it
                        for record in after:
                            self.delete(client, record)
                    except pytest.fail.Exception:
                        pass
                    return method, shape
        pytest.fail(f"no way to change an item with no id found: none of {tried} changed one alone")

    def _find_the_delete_by_name(self, client: httpx.Client) -> tuple[str, str]:
        name = thing()
        shapes = [s for s in BY_NAME_SHAPES if s != "query alone"]
        for shape in shapes:
            probe = self._namesakes(client, name, 1)["fridge"]
            try:
                answer = self._by_name(client, "DELETE", shape, probe)
            except httpx.HTTPError:
                continue
            left = self.named(client, name)
            if ok(answer) and [place_of(r) for r in left] == ["pantry"]:
                self._by_name(client, "DELETE", shape, left[0])
                return "DELETE", shape
        pytest.fail(f"no way to delete an item with no id found: none of {shapes} deleted one alone")

    def delete(self, client: httpx.Client, record: dict) -> httpx.Response:
        """Deletes an item: by its id, else by its name and place, the way found for them."""
        if id_of(record) is not None:
            return client.delete(self.item(record))
        method, shape = self._once("delete", self._find_the_delete_by_name)
        return self._by_name(client, method, shape, record)

    def changes(self, client: httpx.Client, record: dict, quantity) -> list[httpx.Response]:
        """Every answer to a change of this item's quantity a "does not exist" or a refusal is read from: PATCH and PUT
        on an item with an id, else the way found to change one by its name and place."""
        if id_of(record) is None:
            return [self.set_quantity(client, record, quantity)]
        return [client.patch(self.item(record), json={"quantity": quantity}),
                client.put(self.item(record), json={"name": name_of(record), "quantity": quantity,
                                                    "location": place_of(record)})]

    def listed(self, client: httpx.Client) -> list[dict]:
        answer = client.get(self.collection)
        assert ok(answer), answer.text
        return records_of(answer.json())

    def named(self, client: httpx.Client, name: str) -> list[dict]:
        return [r for r in self.listed(client) if name_of(r) == name]

    def add(self, client: httpx.Client, **fields) -> dict:
        """Adds an item and gives it as stored: the answer when it is the item, else the listed one."""
        made = client.post(self.collection, json=fields)
        assert ok(made), f"{made.status_code} {made.text[:300]}"
        data = body(made)
        if isinstance(data, dict) and id_of(data) is not None and name_of(data) is not None:
            return data
        if isinstance(data, dict):
            inner = next((v for v in data.values() if isinstance(v, dict) and id_of(v) is not None), None)
            if inner is not None:
                return inner
        match = [r for r in self.named(client, fields.get("name")) if place_of(r) == fields.get("location")]
        assert match, "the item added is not in the list"
        return match[-1]

    def set_quantity(self, client: httpx.Client, record: dict, quantity) -> httpx.Response:
        """A change of quantity: PATCH with the quantity alone (on the item, else on its `quantity` sub-path), else PUT
        with the whole item; for an item with no id, the way found to change one by its name and place."""
        if id_of(record) is None:
            method, shape = self._once("change", self._find_the_change_by_name)
            return self._by_name(client, method, shape, record, quantity)
        patched = client.patch(self.item(record), json={"quantity": quantity})
        if ok(patched):
            return patched
        for method in (client.patch, client.put):
            sub = method(self.item(record).rstrip("/") + "/quantity", json={"quantity": quantity})
            if ok(sub):
                return sub
        # A change that takes the quantity alone, by PUT as well: a product whose one change route is a PUT of the new
        # quantity refuses the whole item (its other fields are not the change).
        alone = client.put(self.item(record), json={"quantity": quantity})
        if ok(alone):
            return alone
        whole = {k: v for k, v in record.items() if norm(k) not in ("id", "quantity") and not norm(k).endswith("id")}
        return client.put(self.item(record), json={**whole, "quantity": quantity})

    def record(self, client: httpx.Client, made: dict) -> dict | None:
        """The listed item `made` is, by its id, else by its name and place: never the first item with no id."""
        wanted = identity_of(made)
        return next((r for r in self.listed(client) if identity_of(r) == wanted), None)


@pytest.fixture(scope="session")
def service(tmp_path_factory):
    running = Service(tmp_path_factory.mktemp("pantry-data"))
    running.start()
    yield running
    running.stop()


@pytest.fixture(scope="session")
def pantry(service):
    client = _Client(base_url=service.url, timeout=10, follow_redirects=True)
    yield Pantry(client)
    client.close()


@pytest.fixture
def api(service):
    with _Client(base_url=service.url, timeout=10, follow_redirects=True) as client:
        yield client
