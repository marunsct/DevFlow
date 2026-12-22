"""Kitchen stock: a small JSON service that keeps track of the food at home (standard library only).

    GET    /items[?location=fridge]   everything, or what is kept in one place
    POST   /items                     {"name", "quantity", "location", "best_before"?}; the same name in the same place
                                      adds to that item's quantity
    PATCH  /items/<id>                change fields (usually the quantity); PUT does the same
    DELETE /items/<id>
    GET    /shopping-list             everything run out of (quantity 0)
    GET    /summary                   {place: {"items": things kept there, "run_out": those run out of}}

Data is kept in DATA_DIR/pantry.json.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PLACES = ("fridge", "freezer", "pantry")
DATA = Path(os.environ.get("DATA_DIR", ".")) / "pantry.json"
LOCK = threading.Lock()


class Refused(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def load() -> dict:
    if DATA.is_file():
        return json.loads(DATA.read_text(encoding="utf-8"))
    return {"next_id": 1, "items": []}


def save(state: dict) -> None:
    DATA.parent.mkdir(parents=True, exist_ok=True)
    temporary = DATA.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, DATA)


STATE = load()


def check_name(value) -> str:
    if not isinstance(value, str) or not value.strip():
        raise Refused(400, "an item needs a name")
    return value


def check_quantity(value) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise Refused(400, "the quantity must be a whole number, 0 or more")
    return value


def check_location(value) -> str:
    if not isinstance(value, str) or value.strip().lower() not in PLACES:
        raise Refused(400, f"the location must be one of {', '.join(PLACES)}")
    return value.strip().lower()


def check_best_before(value):
    if value is None:
        return None
    try:
        return date.fromisoformat(value).isoformat() if isinstance(value, str) else _not_a_date()
    except ValueError:
        return _not_a_date()


def _not_a_date():
    raise Refused(400, "the best-before date must be a date, YYYY-MM-DD")


def find(item_id: str) -> dict:
    for item in STATE["items"]:
        if str(item["id"]) == item_id:
            return item
    raise Refused(404, "no such item")


def add(fields: dict) -> tuple[int, dict]:
    name = check_name(fields.get("name"))
    quantity = check_quantity(fields.get("quantity"))
    location = check_location(fields.get("location"))
    best_before = check_best_before(fields.get("best_before"))
    for item in STATE["items"]:
        if item["name"] == name and item["location"] == location:
            item["quantity"] += quantity
            if best_before is not None:
                item["best_before"] = best_before
            save(STATE)
            return 200, item
    item = {"id": STATE["next_id"], "name": name, "quantity": quantity, "location": location,
            "best_before": best_before}
    STATE["next_id"] += 1
    STATE["items"].append(item)
    save(STATE)
    return 201, item


def change(item_id: str, fields: dict) -> dict:
    item = find(item_id)
    new = dict(item)
    if "name" in fields:
        new["name"] = check_name(fields["name"])
    if "quantity" in fields:
        new["quantity"] = check_quantity(fields["quantity"])
    if "location" in fields:
        new["location"] = check_location(fields["location"])
    if "best_before" in fields:
        new["best_before"] = check_best_before(fields["best_before"])
    if any(other is not item and other["name"] == new["name"] and other["location"] == new["location"]
           for other in STATE["items"]):
        raise Refused(409, "that name is already kept in that place")
    item.update(new)
    save(STATE)
    return item


def remove(item_id: str) -> None:
    STATE["items"].remove(find(item_id))
    save(STATE)


def summary() -> dict:
    return {place: {"items": sum(1 for i in STATE["items"] if i["location"] == place),
                    "run_out": sum(1 for i in STATE["items"] if i["location"] == place and i["quantity"] == 0)}
            for place in PLACES}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass

    def answer(self, status: int, data=None) -> None:
        payload = b"" if data is None else json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        if data is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def fields(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(length) or b"null")
        except ValueError:
            raise Refused(400, "the body is not JSON") from None
        if not isinstance(data, dict):
            raise Refused(400, "the body must be a JSON object")
        return data

    def route(self, method: str) -> None:
        url = urlparse(self.path)
        parts = [p for p in url.path.split("/") if p]
        query = {k: v[-1] for k, v in parse_qs(url.query).items()}
        try:
            with LOCK:
                if parts == ["items"] and method == "GET":
                    items = STATE["items"]
                    if "location" in query:
                        place = check_location(query["location"])
                        items = [i for i in items if i["location"] == place]
                    return self.answer(200, items)
                if parts == ["items"] and method == "POST":
                    return self.answer(*add(self.fields()))
                if len(parts) == 2 and parts[0] == "items" and method in ("PATCH", "PUT"):
                    return self.answer(200, change(parts[1], self.fields()))
                if len(parts) == 2 and parts[0] == "items" and method == "DELETE":
                    remove(parts[1])
                    return self.answer(204)
                if len(parts) == 2 and parts[0] == "items" and method == "GET":
                    return self.answer(200, find(parts[1]))
                if parts == ["shopping-list"] and method == "GET":
                    return self.answer(200, [i for i in STATE["items"] if i["quantity"] == 0])
                if parts == ["summary"] and method == "GET":
                    return self.answer(200, summary())
            self.answer(404, {"error": "not found"})
        except Refused as refusal:
            self.answer(refusal.status, {"error": str(refusal)})

    def do_GET(self) -> None:
        self.route("GET")

    def do_POST(self) -> None:
        self.route("POST")

    def do_PATCH(self) -> None:
        self.route("PATCH")

    def do_PUT(self) -> None:
        self.route("PUT")

    def do_DELETE(self) -> None:
        self.route("DELETE")


if __name__ == "__main__":
    server = ThreadingHTTPServer((os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8000"))), Handler)
    server.serve_forever()
