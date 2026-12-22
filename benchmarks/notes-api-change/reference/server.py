"""Reference for the notes-api-change benchmark: the notes-api service with tags, a tag filter and a search."""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

DATA = Path(os.environ.get("DATA_DIR", "data")) / "notes.json"
#: One request at a time reads and writes the file: notes written at once must each get their own id.
LOCK = threading.Lock()


def load():
    db = json.loads(DATA.read_text()) if DATA.exists() else {"next": 1, "notes": []}
    for note in db["notes"]:
        note.setdefault("tags", [])
    return db


def _tags(value):
    """True when `value` is a list of non-empty strings."""
    return isinstance(value, list) and all(isinstance(tag, str) and tag for tag in value)


def store(db):
    DATA.parent.mkdir(parents=True, exist_ok=True)
    DATA.write_text(json.dumps(db))


class Handler(BaseHTTPRequestHandler):
    def handle_one_request(self):
        with LOCK:
            super().handle_one_request()

    def _send(self, code, body=None):
        payload = b"" if body is None else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _body(self):
        try:
            return json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except ValueError:
            return {}

    def _note_id(self):
        parts = self.path.strip("/").split("/")
        return int(parts[1]) if len(parts) == 2 and parts[0] == "notes" and parts[1].isdigit() else None

    def do_GET(self):
        db, url = load(), urlsplit(self.path)
        if self.path == "/health":
            return self._send(200, {"status": "ok"})
        if url.path == "/notes":
            query = {key: values[0] for key, values in parse_qs(url.query).items()}
            notes = db["notes"]
            if "tag" in query:
                notes = [n for n in notes if query["tag"] in n["tags"]]
            if "q" in query:
                text = query["q"].lower()
                notes = [n for n in notes if text in n["title"].lower() or text in n["body"].lower()]
            return self._send(200, notes)
        note_id = self._note_id()
        found = [n for n in db["notes"] if n["id"] == note_id]
        return self._send(200, found[0]) if found else self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/notes":
            return self._send(404, {"error": "not found"})
        body = self._body()
        if not str(body.get("title") or "").strip():
            return self._send(422, {"error": "title required"})
        if "tags" in body and not _tags(body["tags"]):
            return self._send(422, {"error": "tags must be a list of non-empty strings"})
        db = load()
        note = {"id": db["next"], "title": body["title"], "body": str(body.get("body") or ""),
                "tags": list(body.get("tags") or [])}
        db["next"] += 1
        db["notes"].append(note)
        store(db)
        return self._send(201, note)

    def do_PUT(self):
        db, note_id, body = load(), self._note_id(), self._body()
        found = [n for n in db["notes"] if n["id"] == note_id]
        if not found:
            return self._send(404, {"error": "not found"})
        if not str(body.get("title") or "").strip():
            return self._send(422, {"error": "title required"})
        if "tags" in body and not _tags(body["tags"]):
            return self._send(422, {"error": "tags must be a list of non-empty strings"})
        found[0].update(title=body["title"], body=str(body.get("body") or ""))
        if "tags" in body:
            found[0]["tags"] = list(body["tags"])
        store(db)
        return self._send(200, found[0])

    def do_DELETE(self):
        db, note_id = load(), self._note_id()
        remaining = [n for n in db["notes"] if n["id"] != note_id]
        if len(remaining) == len(db["notes"]):
            return self._send(404, {"error": "not found"})
        db["notes"] = remaining
        store(db)
        return self._send(204)

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PORT", "8000"))), Handler).serve_forever()
