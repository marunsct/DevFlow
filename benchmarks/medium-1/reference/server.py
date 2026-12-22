"""Reference implementation of the medium-1 benchmark (a team task dashboard), standard library only.

SQLite under DATA_DIR (the brief allows it when no database URL is configured), HS256 JWT access tokens signed with a
secret kept under DATA_DIR, refresh tokens stored so a logout can retire them, and one small page as the web UI.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

DATA = Path(os.environ.get("DATA_DIR", "data"))
DATA.mkdir(parents=True, exist_ok=True)
SECRET_FILE = DATA / "secret.key"
if not SECRET_FILE.exists():
    SECRET_FILE.write_text(secrets.token_hex(32))
SECRET = SECRET_FILE.read_text().strip().encode()
ACCESS_SECONDS = 15 * 60
STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high", "urgent")
FIELDS = ("title", "description", "status", "priority", "due_date", "category", "tags", "assignee")

LOCK = threading.RLock()
DB = sqlite3.connect(DATA / "tasks.db", check_same_thread=False)
# Migrations: each runs once, in order, recorded in schema_version.
MIGRATIONS = [
    "CREATE TABLE users (name TEXT PRIMARY KEY, salt TEXT NOT NULL, hash TEXT NOT NULL);"
    "CREATE TABLE refresh_tokens (token TEXT PRIMARY KEY, name TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0);"
    "CREATE TABLE tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT NOT NULL, title TEXT NOT NULL,"
    " description TEXT NOT NULL DEFAULT '', status TEXT NOT NULL, priority TEXT NOT NULL, due_date TEXT,"
    " category TEXT, tags TEXT NOT NULL DEFAULT '[]', assignee TEXT);",
]
DB.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
_done = DB.execute("SELECT MAX(version) FROM schema_version").fetchone()[0] or 0
for _number, _sql in enumerate(MIGRATIONS, start=1):
    if _number > _done:
        DB.executescript(_sql)
        DB.execute("INSERT INTO schema_version VALUES (?)", (_number,))
DB.commit()


class Refused(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def make_access_token(name):
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64(json.dumps({"sub": name, "exp": int(time.time()) + ACCESS_SECONDS, "type": "access"}).encode())
    signature = _b64(hmac.new(SECRET, f"{head}.{body}".encode(), hashlib.sha256).digest())
    return f"{head}.{body}.{signature}"


def read_access_token(token):
    try:
        head, body, signature = token.split(".")
        wanted = _b64(hmac.new(SECRET, f"{head}.{body}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(wanted, signature):
            return None
        claims = json.loads(_unb64(body))
    except (ValueError, TypeError):
        return None
    if claims.get("type") != "access" or claims.get("exp", 0) < time.time():
        return None
    return claims.get("sub")


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()


def _today():
    return datetime.now(timezone.utc).date().isoformat()


def _row_to_task(row):
    keys = ("id", "owner", "title", "description", "status", "priority", "due_date", "category", "tags", "assignee")
    task = dict(zip(keys, row))
    task["tags"] = json.loads(task["tags"])
    return task


SELECT = "SELECT id, owner, title, description, status, priority, due_date, category, tags, assignee FROM tasks"


def _valid(fields, creating):
    """The fields to store, checked; Refused(422) for any the brief says is refused."""
    clean = {}
    for key in FIELDS:
        if key not in fields:
            continue
        value = fields[key]
        if key == "title":
            if not isinstance(value, str) or not value.strip():
                raise Refused(422, "title must not be empty")
        elif key == "description":
            value = "" if value is None else value
            if not isinstance(value, str):
                raise Refused(422, "description must be text")
        elif key == "status" and value not in STATUSES:
            raise Refused(422, f"status must be one of {', '.join(STATUSES)}")
        elif key == "priority" and value not in PRIORITIES:
            raise Refused(422, f"priority must be one of {', '.join(PRIORITIES)}")
        elif key == "due_date" and value is not None:
            try:
                if not isinstance(value, str) or len(value) != 10:
                    raise ValueError
                date.fromisoformat(value)
            except ValueError:
                raise Refused(422, "due_date must be YYYY-MM-DD") from None
        elif key == "category" and value is not None and not isinstance(value, str):
            raise Refused(422, "category must be text")
        elif key == "tags":
            if not isinstance(value, list) or not all(isinstance(tag, str) for tag in value):
                raise Refused(422, "tags must be a list of text")
            value = json.dumps(value)
        elif key == "assignee" and value is not None:
            if not isinstance(value, str) or not DB.execute("SELECT 1 FROM users WHERE name = ?", (value,)).fetchone():
                raise Refused(422, "the assignee has no account")
        clean[key] = value
    if creating and "title" not in clean:
        raise Refused(422, "title is required")
    return clean


def _visible(task_id, who):
    row = DB.execute(f"{SELECT} WHERE id = ?", (task_id,)).fetchone()
    if not row:
        raise Refused(404, "no such task")
    task = _row_to_task(row)
    if who not in (task["owner"], task["assignee"]):
        raise Refused(404, "no such task")
    return task


def _visible_tasks(who):
    rows = DB.execute(f"{SELECT} WHERE owner = ? OR assignee = ? ORDER BY id", (who, who)).fetchall()
    return [_row_to_task(row) for row in rows]


def _filtered(tasks, query):
    def one(name):
        return (query.get(name) or [None])[0]

    for name in ("status", "priority", "category", "assignee"):
        wanted = one(name)
        if wanted is not None:
            tasks = [t for t in tasks if t[name] == wanted]
    if one("tag") is not None:
        tasks = [t for t in tasks if one("tag") in t["tags"]]
    if one("due_before") is not None:
        tasks = [t for t in tasks if t["due_date"] and t["due_date"] <= one("due_before")]
    if one("q"):
        needle = one("q").lower()
        tasks = [t for t in tasks if needle in t["title"].lower() or needle in (t["description"] or "").lower()]
    return tasks


OPENAPI = {
    "openapi": "3.0.3",
    "info": {"title": "Team Task Dashboard", "version": "1.0.0"},
    "components": {"securitySchemes": {"bearer": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}}},
    "paths": {
        "/auth/register": {"post": {"summary": "Register", "responses": {"201": {"description": "registered"},
                                                                         "409": {"description": "taken"}}}},
        "/auth/login": {"post": {"summary": "Log in", "responses": {"200": {"description": "tokens"},
                                                                    "401": {"description": "no match"}}}},
        "/auth/refresh": {"post": {"summary": "New access token", "responses": {"200": {"description": "token"}}}},
        "/auth/logout": {"post": {"summary": "Retire a refresh token", "responses": {"204": {"description": "out"}}}},
        "/tasks": {"get": {"summary": "List visible tasks, filtered", "security": [{"bearer": []}],
                           "responses": {"200": {"description": "tasks"}}},
                   "post": {"summary": "Create a task", "security": [{"bearer": []}],
                            "responses": {"201": {"description": "created"}, "422": {"description": "refused"}}}},
        "/tasks/{id}": {"get": {"summary": "One task", "responses": {"200": {"description": "task"}}},
                        "patch": {"summary": "Change a task", "responses": {"200": {"description": "task"}}},
                        "delete": {"summary": "Delete a task", "responses": {"204": {"description": "deleted"}}}},
        "/reminders": {"get": {"summary": "Due and not done", "responses": {"200": {"description": "tasks"}}}},
        "/stats": {"get": {"summary": "Counts", "responses": {"200": {"description": "statistics"}}}},
        "/health": {"get": {"summary": "Health", "responses": {"200": {"description": "up"}}}},
    },
}

PAGE = (Path(__file__).parent / "index.html").read_bytes()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, body=None, content_type="application/json"):
        payload = b"" if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _body(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            raise Refused(400, "the body is not JSON") from None
        if not isinstance(data, dict):
            raise Refused(400, "the body must be a JSON object")
        return data

    def _who(self):
        auth = self.headers.get("Authorization") or ""
        name = read_access_token(auth[7:]) if auth.startswith("Bearer ") else None
        if name is None:
            raise Refused(401, "a valid access token is required")
        return name

    def _route(self, method):
        url = urlsplit(self.path)
        parts = [p for p in url.path.split("/") if p]
        try:
            with LOCK:
                return self._handle(method, parts, parse_qs(url.query))
        except Refused as refused:
            return self._send(refused.code, {"error": refused.message})

    def _handle(self, method, parts, query):
        if method == "GET" and not parts:
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if method == "GET" and parts == ["health"]:
            return self._send(200, {"status": "ok"})
        if method == "GET" and parts == ["openapi.json"]:
            return self._send(200, OPENAPI)
        if method == "POST" and len(parts) == 2 and parts[0] == "auth":
            return self._auth(parts[1], self._body())
        if parts[:1] in (["tasks"], ["reminders"], ["stats"]):
            who = self._who()
            if parts == ["tasks"] and method == "GET":
                return self._send(200, _filtered(_visible_tasks(who), query))
            if parts == ["tasks"] and method == "POST":
                fields = _valid(self._body(), creating=True)
                fields.setdefault("status", "todo")
                fields.setdefault("priority", "medium")
                fields["owner"] = who
                names = list(fields)
                cursor = DB.execute(f"INSERT INTO tasks ({', '.join(names)}) VALUES ({', '.join('?' * len(names))})",
                                    [fields[n] for n in names])
                DB.commit()
                return self._send(201, _visible(cursor.lastrowid, who))
            if len(parts) == 2 and parts[0] == "tasks" and parts[1].isdigit():
                task = _visible(int(parts[1]), who)
                if method == "GET":
                    return self._send(200, task)
                if method == "PATCH":
                    fields = _valid(self._body(), creating=False)
                    if fields:
                        DB.execute(f"UPDATE tasks SET {', '.join(f'{n} = ?' for n in fields)} WHERE id = ?",
                                   [*fields.values(), task["id"]])
                        DB.commit()
                    return self._send(200, _visible(task["id"], who))
                if method == "DELETE":
                    if task["owner"] != who:
                        raise Refused(403, "only the owner may delete a task")
                    DB.execute("DELETE FROM tasks WHERE id = ?", (task["id"],))
                    DB.commit()
                    return self._send(204)
            if parts == ["reminders"] and method == "GET":
                due = [t for t in _visible_tasks(who)
                       if t["status"] != "done" and t["due_date"] and t["due_date"] <= _today()]
                return self._send(200, sorted(due, key=lambda t: (t["due_date"], t["id"])))
            if parts == ["stats"] and method == "GET":
                tasks = _visible_tasks(who)
                return self._send(200, {
                    "total": len(tasks),
                    "by_status": {s: sum(t["status"] == s for t in tasks) for s in STATUSES},
                    "by_priority": {p: sum(t["priority"] == p for t in tasks) for p in PRIORITIES},
                    "overdue": sum(t["status"] != "done" and bool(t["due_date"]) and t["due_date"] < _today()
                                   for t in tasks),
                })
        raise Refused(404, "not found")

    def _auth(self, action, body):
        if action in ("register", "login"):
            name, password = body.get("username"), body.get("password")
            if not isinstance(name, str) or not isinstance(password, str) or not name.strip() or not password:
                raise Refused(422, "username and password are required")
            row = DB.execute("SELECT salt, hash FROM users WHERE name = ?", (name,)).fetchone()
            if action == "register":
                if row:
                    raise Refused(409, "that username is taken")
                salt = secrets.token_hex(16)
                DB.execute("INSERT INTO users VALUES (?, ?, ?)", (name, salt, _hash(password, salt)))
                DB.commit()
                return self._send(201, {"username": name})
            if not row or not hmac.compare_digest(row[1], _hash(password, row[0])):
                raise Refused(401, "the username and password do not match an account")
            refresh = secrets.token_urlsafe(32)
            DB.execute("INSERT INTO refresh_tokens (token, name) VALUES (?, ?)", (refresh, name))
            DB.commit()
            return self._send(200, {"access_token": make_access_token(name), "refresh_token": refresh,
                                    "token_type": "bearer"})
        if action in ("refresh", "logout"):
            token = body.get("refresh_token")
            row = DB.execute("SELECT name, revoked FROM refresh_tokens WHERE token = ?",
                             (token if isinstance(token, str) else "",)).fetchone()
            if not row or row[1]:
                raise Refused(401, "the refresh token is not valid")
            if action == "logout":
                DB.execute("UPDATE refresh_tokens SET revoked = 1 WHERE token = ?", (token,))
                DB.commit()
                return self._send(204)
            return self._send(200, {"access_token": make_access_token(row[0]), "token_type": "bearer"})
        raise Refused(404, "not found")

    def do_GET(self):
        self._route("GET")

    def do_POST(self):
        self._route("POST")

    def do_PATCH(self):
        self._route("PATCH")

    def do_DELETE(self):
        self._route("DELETE")


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PORT", "8000"))), Handler).serve_forever()
