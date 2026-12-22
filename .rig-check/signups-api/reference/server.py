"""Workshop sign-ups: a small JSON service with places, a waiting list and cancellations (standard library only).

    GET    /workshops                          every workshop with its places still free
    POST   /workshops                          {"name", "places"}
    GET    /workshops/<id>                     the workshop, who has a place ("attendees") and who waits ("waitlist")
    POST   /workshops/<id>/signups             {"name"}: a place while there is one, else the back of the waiting list
    DELETE /workshops/<id>/signups/<name>      cancel; a place given up goes to the first one waiting

Data is kept in DATA_DIR/signups.json.
"""

from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

DATA = Path(os.environ.get("DATA_DIR", ".")) / "signups.json"
LOCK = threading.Lock()


class Refused(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def load() -> dict:
    if DATA.is_file():
        return json.loads(DATA.read_text(encoding="utf-8"))
    return {"next_id": 1, "workshops": [], "signups": []}


def save() -> None:
    DATA.parent.mkdir(parents=True, exist_ok=True)
    temporary = DATA.with_suffix(".tmp")
    temporary.write_text(json.dumps(STATE, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, DATA)


STATE = load()


def new_id() -> int:
    made = STATE["next_id"]
    STATE["next_id"] += 1
    return made


def check_name(value) -> str:
    if not isinstance(value, str) or not value.strip():
        raise Refused(400, "a name is needed")
    return value


def check_places(value) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise Refused(400, "places must be a whole number, 1 or more")
    return value


def workshop(key: str) -> dict:
    found = next((w for w in STATE["workshops"] if str(w["id"]) == key), None)
    if found is None:
        raise Refused(404, "no such workshop")
    return found


def rows_of(w: dict) -> list[dict]:
    return sorted((s for s in STATE["signups"] if s["workshop_id"] == w["id"]), key=lambda s: s["id"])


def shown(w: dict) -> dict:
    rows = rows_of(w)
    placed = [s["name"] for s in rows if s["status"] == "placed"]
    return {**w, "free": w["places"] - len(placed), "attendees": placed,
            "waitlist": [s["name"] for s in rows if s["status"] == "waiting"]}


def add_workshop(fields: dict) -> dict:
    name = check_name(fields.get("name"))
    places = check_places(fields.get("places"))
    made = {"id": new_id(), "name": name, "places": places}
    STATE["workshops"].append(made)
    save()
    return shown(made)


def sign_up(w: dict, fields: dict) -> dict:
    name = check_name(fields.get("name"))
    rows = rows_of(w)
    if any(s["name"] == name for s in rows):
        raise Refused(409, "already signed up for this workshop")
    placed = sum(1 for s in rows if s["status"] == "placed")
    row = {"id": new_id(), "workshop_id": w["id"], "name": name,
           "status": "placed" if placed < w["places"] else "waiting"}
    STATE["signups"].append(row)
    save()
    return row


def cancel(w: dict, name: str) -> None:
    row = next((s for s in STATE["signups"] if s["workshop_id"] == w["id"] and s["name"] == name), None)
    if row is None:
        raise Refused(404, "not signed up for this workshop")
    STATE["signups"].remove(row)
    if row["status"] == "placed":
        first = next((s for s in rows_of(w) if s["status"] == "waiting"), None)
        if first is not None:
            first["status"] = "placed"
    save()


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
        parts = [unquote(p) for p in urlparse(self.path).path.split("/") if p]
        try:
            with LOCK:
                if parts == ["workshops"] and method == "GET":
                    return self.answer(200, [shown(w) for w in STATE["workshops"]])
                if parts == ["workshops"] and method == "POST":
                    return self.answer(201, add_workshop(self.fields()))
                if len(parts) >= 2 and parts[0] == "workshops":
                    w = workshop(parts[1])
                    if len(parts) == 2 and method == "GET":
                        return self.answer(200, shown(w))
                    if parts[2:] == ["signups"] and method == "POST":
                        return self.answer(201, sign_up(w, self.fields()))
                    if parts[2:] == ["signups"] and method == "GET":
                        return self.answer(200, rows_of(w))
                    if len(parts) == 4 and parts[2] == "signups" and method == "DELETE":
                        cancel(w, parts[3])
                        return self.answer(204)
            self.answer(404, {"error": "not found"})
        except Refused as refusal:
            self.answer(refusal.status, {"error": str(refusal)})

    def do_GET(self) -> None:
        self.route("GET")

    def do_POST(self) -> None:
        self.route("POST")

    def do_DELETE(self) -> None:
        self.route("DELETE")


if __name__ == "__main__":
    server = ThreadingHTTPServer((os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8000"))), Handler)
    server.serve_forever()
