"""Reference product for the polls-api rig check: standard library only, a JSON file under DATA_DIR."""
import json
import os
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA = Path(os.environ.get("DATA_DIR", "data"))
DATA.mkdir(parents=True, exist_ok=True)
STORE = DATA / "polls.json"
LOCK = threading.Lock()
polls = json.loads(STORE.read_text()) if STORE.is_file() else {}


def save():
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(polls))
    os.replace(tmp, STORE)


def public(poll):
    return {k: poll[k] for k in ("id", "question", "options", "open")}


def results(poll):
    total = len(poll["votes"])
    rows = []
    for option in poll["options"]:
        n = sum(1 for v in poll["votes"].values() if v == option)
        rows.append({"option": option, "votes": n, "percent": round(100 * n / total, 1) if total else 0})
    return {"total": total, "results": rows}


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
            return None
        return value if isinstance(value, dict) else None

    def do_GET(self):
        parts = [p for p in self.path.split("?")[0].split("/") if p]
        with LOCK:
            if parts == ["polls"]:
                return self.send(200, [public(p) for p in polls.values()])
            if len(parts) >= 2 and parts[0] == "polls":
                poll = polls.get(parts[1])
                if not poll:
                    return self.send(404, {"error": "no such poll"})
                if len(parts) == 2:
                    return self.send(200, public(poll))
                if parts[2:] == ["results"]:
                    return self.send(200, results(poll))
        self.send(404, {"error": "not found"})

    def do_POST(self):
        parts = [p for p in self.path.split("?")[0].split("/") if p]
        body = self.body() or {}
        with LOCK:
            if parts == ["polls"]:
                question, options = body.get("question"), body.get("options")
                if (not isinstance(question, str) or not question.strip() or not isinstance(options, list)
                        or len(options) < 2 or not all(isinstance(o, str) and o.strip() for o in options)
                        or len(set(options)) != len(options)):
                    return self.send(400, {"error": "a poll needs a question and two different options"})
                poll = {"id": uuid.uuid4().hex[:8], "question": question, "options": options, "open": True, "votes": {}}
                polls[poll["id"]] = poll
                save()
                return self.send(201, public(poll))
            if len(parts) == 3 and parts[0] == "polls":
                poll = polls.get(parts[1])
                if not poll:
                    return self.send(404, {"error": "no such poll"})
                if parts[2] == "close":
                    poll["open"] = False
                    save()
                    return self.send(200, public(poll))
                if parts[2] == "votes":
                    voter, option = body.get("voter"), body.get("option")
                    if not isinstance(voter, str) or not voter.strip() or option not in poll["options"]:
                        return self.send(400, {"error": "a vote needs a voter and one of the poll's options"})
                    if not poll["open"]:
                        return self.send(409, {"error": "the poll is closed"})
                    key = voter.strip().casefold()
                    if key in poll["votes"]:
                        return self.send(409, {"error": "already voted"})
                    poll["votes"][key] = option
                    save()
                    return self.send(201, {"voter": voter, "option": option})
        self.send(404, {"error": "not found"})

    def log_message(self, *args):
        pass


ThreadingHTTPServer((os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8000"))), Handler).serve_forever()
