"""Reference product for the roombook-api rig check: standard library only, a JSON file under DATA_DIR."""
import json
import os
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

DATA = Path(os.environ.get("DATA_DIR", "data"))
DATA.mkdir(parents=True, exist_ok=True)
STORE = DATA / "rooms.json"
LOCK = threading.Lock()
db = json.loads(STORE.read_text()) if STORE.is_file() else {"next": 1, "rooms": [], "bookings": []}
FORMAT = "%Y-%m-%dT%H:%M"


def save():
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(db))
    os.replace(tmp, STORE)


def new_id():
    db["next"] += 1
    return db["next"] - 1


def moment(text):
    try:
        return datetime.strptime(text, FORMAT) if isinstance(text, str) else None
    except ValueError:
        return None


def overlaps(booking, start, end):
    return moment(booking["start"]) < end and start < moment(booking["end"])


def count(value):
    """A whole number of 1 or more, or None when it is not one (a bool is not a number here)."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 1 else None


def times_refused(start, end):
    return start is None or end is None or end <= start or end.date() != start.date()


for _room in db["rooms"]:
    _room.setdefault("capacity", None)
for _booking in db["bookings"]:
    _booking.setdefault("people", None)


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body=None):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        try:
            value = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null")
        except ValueError:
            return {}
        return value if isinstance(value, dict) else {}

    def room(self, ident):
        return next((r for r in db["rooms"] if str(r["id"]) == str(ident)), None)

    def do_GET(self):
        url = urlsplit(self.path)
        parts = [p for p in url.path.split("/") if p]
        with LOCK:
            if parts == ["rooms"]:
                return self.send(200, db["rooms"])
            if len(parts) == 3 and parts[0] == "rooms" and parts[2] == "bookings":
                room = self.room(parts[1])
                if not room:
                    return self.send(404, {"error": "no such room"})
                day = (parse_qs(url.query).get("date") or [None])[0]
                found = [b for b in db["bookings"] if b["room"] == room["id"]
                         and (day is None or b["start"].startswith(day + "T"))]
                return self.send(200, sorted(found, key=lambda b: b["start"]))
        self.send(404, {"error": "not found"})

    def do_POST(self):
        parts = [p for p in urlsplit(self.path).path.split("/") if p]
        body = self.body()
        with LOCK:
            if parts == ["rooms"]:
                name = body.get("name")
                if not isinstance(name, str) or not name.strip():
                    return self.send(400, {"error": "a room needs a name"})
                capacity = body.get("capacity")
                if capacity is not None and count(capacity) is None:
                    return self.send(400, {"error": "a capacity is a whole number of 1 or more"})
                room = {"id": new_id(), "name": name, "capacity": capacity}
                db["rooms"].append(room)
                save()
                return self.send(201, room)
            if parts == ["bookings"]:
                start, end = moment(body.get("start")), moment(body.get("end"))
                if times_refused(start, end):
                    return self.send(400, {"error": "a booking ends after it starts, on the same day"})
                people = body.get("people")
                if people is not None and count(people) is None:
                    return self.send(400, {"error": "people is a whole number of 1 or more"})
                room = self.room(body.get("room"))
                if not room:
                    return self.send(404, {"error": "no such room"})
                if people is not None and room.get("capacity") is not None and people > room["capacity"]:
                    return self.send(400, {"error": "the room does not hold that many people"})
                if any(b["room"] == room["id"] and overlaps(b, start, end) for b in db["bookings"]):
                    return self.send(409, {"error": "the room is booked then"})
                booking = {"id": new_id(), "room": room["id"], "title": body.get("title") or "",
                           "start": body["start"], "end": body["end"], "people": people}
                db["bookings"].append(booking)
                save()
                return self.send(201, booking)
        self.send(404, {"error": "not found"})

    def do_PATCH(self):
        parts = [p for p in urlsplit(self.path).path.split("/") if p]
        body = self.body()
        with LOCK:
            if len(parts) == 2 and parts[0] == "bookings":
                booking = next((b for b in db["bookings"] if str(b["id"]) == parts[1]), None)
                if not booking:
                    return self.send(404, {"error": "no such booking"})
                changed = {**booking, **{k: body[k] for k in ("title", "start", "end") if k in body}}
                start, end = moment(changed["start"]), moment(changed["end"])
                if times_refused(start, end) or not isinstance(changed["title"], str):
                    return self.send(400, {"error": "a booking ends after it starts, on the same day"})
                if any(b is not booking and b["room"] == booking["room"] and overlaps(b, start, end)
                       for b in db["bookings"]):
                    return self.send(409, {"error": "the room is booked then"})
                booking.update(changed)
                save()
                return self.send(200, booking)
        self.send(404, {"error": "not found"})

    def do_DELETE(self):
        parts = [p for p in urlsplit(self.path).path.split("/") if p]
        with LOCK:
            if len(parts) == 2 and parts[0] == "bookings":
                found = [b for b in db["bookings"] if str(b["id"]) == parts[1]]
                if not found:
                    return self.send(404, {"error": "no such booking"})
                db["bookings"].remove(found[0])
                save()
                self.send_response(204)
                self.end_headers()
                return
        self.send(404, {"error": "not found"})

    def log_message(self, *args):
        pass


ThreadingHTTPServer((os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8000"))), Handler).serve_forever()
