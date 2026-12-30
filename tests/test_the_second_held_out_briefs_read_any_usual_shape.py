"""The four second held-out customer briefs' rigs find a right product in any usual spelling, and fail a wrong one.

`signups-api`, `dupes-cli`, `openhours-lib` and `countdown-page` (2026-12-13) leave open every name a customer would
not state: a service's routes and field names, how a program is started, a library's export names, a page's labels.
Rigs that assumed one spelling scored right products wrong before (one route for listing a subset, one field name for
a date, one way to start the program). So each rig is run here the way the scorer runs it - a copy of the benchmark's
hidden or quality folder, run by pytest or Playwright with the product's folder in `PRODUCT_DIR` - against two right
products written below (four for the library: one takes the moment as a date and a time, the way a correct delivered
product was scored 0 when the rig tried only one `datetime`, and one whose functions take the week the package's own
parser made, the way a correct delivered product was scored 0 when the rig gave them only the text; five for the service: three with no OpenAPI document, each
spelling one part a way the rig had not guessed; four for the page: two correct delivered pages lost a test when the
rig read a screen reader's "Removed X" as the entry still shown), which take every open choice differently and
must score full marks; a product with one plausible bug, which must lose exactly the tests aimed at it; and an empty
product, whose every test must fail saying what the "rig could not find". The page family needs Playwright, found where
the scorer keeps its runner (`$BENCH_RUNNERS/node`, default `/tmp/bench-runners/node`), and is skipped where there is none.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS = ROOT / "benchmarks"
SECOND = ("signups-api", "dupes-cli", "openhours-lib", "countdown-page")


# signups-api, right: /workshops with `name` and `places`, int ids, a workshop's attendees and waitlist,
# DELETE /workshops/{id}/signups/{name}.
SIGNUPS_REST = {
    'server.py': r'''import json, os, re, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

STORE = Path(os.environ.get("DATA_DIR", ".")) / "workshops.json"
LOCK = threading.Lock()

def load():
    return json.loads(STORE.read_text()) if STORE.exists() else {"next": 1, "workshops": {}}

def save(data):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(data))

def row(w):
    return {"id": w["id"], "name": w["name"], "places": w["places"],
            "free_places": max(0, w["places"] - len(w["attendees"]))}

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, data=None):
        raw = b"" if data is None else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def read(self):
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null")
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    def do_GET(self):
        with LOCK:
            data = load()
            if self.path in ("/", "/workshops"):
                return self.send(200, [row(w) for w in data["workshops"].values()])
            m = re.fullmatch(r"/workshops/(\d+)", self.path)
            if m and m.group(1) in data["workshops"]:
                w = data["workshops"][m.group(1)]
                return self.send(200, {**row(w), "attendees": w["attendees"], "waitlist": w["waitlist"]})
            self.send(404, {"error": "not found"})

    def do_POST(self):
        with LOCK:
            data = load()
            sent = self.read()
            if self.path == "/workshops":
                places = (sent or {}).get("places")
                name = (sent or {}).get("name")
                if not isinstance(name, str) or not name.strip() or not isinstance(places, int) \
                        or isinstance(places, bool) or places < 1:
                    return self.send(400, {"error": "a workshop needs a name and at least one place"})
                w = {"id": data["next"], "name": name, "places": places, "attendees": [], "waitlist": []}
                data["workshops"][str(w["id"])] = w
                data["next"] += 1
                save(data)
                return self.send(201, row(w))
            m = re.fullmatch(r"/workshops/(\d+)/signups", self.path)
            if not m or m.group(1) not in data["workshops"]:
                return self.send(404, {"error": "no such workshop"})
            w = data["workshops"][m.group(1)]
            name = (sent or {}).get("name")
            if not isinstance(name, str) or not name.strip():
                return self.send(400, {"error": "a sign-up needs a name"})
            if name in w["attendees"] or name in w["waitlist"]:
                return self.send(409, {"error": "already signed up"})
            if len(w["attendees"]) < w["places"]:
                w["attendees"].append(name)
                status = "place"
            else:
                w["waitlist"].append(name)
                status = "waiting"
            save(data)
            self.send(201, {"name": name, "status": status})

    def do_DELETE(self):
        with LOCK:
            data = load()
            m = re.fullmatch(r"/workshops/(\d+)/signups/(.+)", self.path)
            if not m or m.group(1) not in data["workshops"]:
                return self.send(404, {"error": "no such workshop"})
            w, name = data["workshops"][m.group(1)], unquote(m.group(2))
            if name in w["attendees"]:
                w["attendees"].remove(name)
                if w["waitlist"]:
                    w["attendees"].append(w["waitlist"].pop(0))
            elif name in w["waitlist"]:
                w["waitlist"].remove(name)
            else:
                return self.send(404, {"error": "not signed up"})
            save(data)
            self.send(204)

ThreadingHTTPServer((os.environ.get("HOST", "127.0.0.1"), int(os.environ["PORT"])), Handler).serve_forever()
''',
    'start.sh': r'''exec python3 server.py
''',
}


# signups-api, right and spelled the other way: an OpenAPI document, /api/events with `title` and `capacity`, uuid
# ids, a list wrapped in an object, a collection of registrations beside the events naming `event_id` and `participant`,
# rows saying their `state` with a `position`, and a cancellation by the registration's id.
SIGNUPS_ELSEWHERE = {
    'app.py': r'''import json, os, threading, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

STORE = Path(os.environ.get("DATA_DIR", ".")) / "events.json"
LOCK = threading.Lock()
SPEC = {"openapi": "3.0.0", "paths": {"/api/events": {"get": {}, "post": {}},
                                      "/api/registrations": {"get": {}, "post": {}},
                                      "/api/registrations/{registration_id}": {"delete": {}}}}

def load():
    return json.loads(STORE.read_text()) if STORE.exists() else {"events": [], "registrations": []}

def save(data):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(data))

def lines(data, event_id):
    """The event's registrations in the order they came, each saying whether it holds a spot."""
    event = next(e for e in data["events"] if e["id"] == event_id)
    mine = [r for r in data["registrations"] if r["event_id"] == event_id]
    out, waiting = [], 0
    for index, r in enumerate(mine):
        if index < event["capacity"]:
            out.append({"registrationId": r["id"], "participant": r["participant"], "state": "confirmed"})
        else:
            waiting += 1
            out.append({"registrationId": r["id"], "participant": r["participant"], "state": "waitlisted",
                        "position": waiting})
    return out

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, data=None):
        raw = b"" if data is None else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def read(self):
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null")
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    def do_GET(self):
        url = urlsplit(self.path)
        with LOCK:
            data = load()
            if url.path == "/openapi.json":
                return self.send(200, SPEC)
            if url.path == "/api/events":
                rows = [{**e, "spotsLeft": max(0, e["capacity"] - len(lines(data, e["id"])))} for e in data["events"]]
                return self.send(200, {"events": rows})
            if url.path == "/api/registrations":
                event_id = parse_qs(url.query).get("event_id", [None])[0]
                if not any(e["id"] == event_id for e in data["events"]):
                    return self.send(404, {"detail": "event not found"})
                return self.send(200, {"registrations": lines(data, event_id)})
            self.send(404, {"detail": "Not Found"})

    def do_POST(self):
        with LOCK:
            data = load()
            sent = self.read() or {}
            if self.path == "/api/events":
                title, capacity = sent.get("title"), sent.get("capacity")
                if not isinstance(title, str) or not title or type(capacity) is not int or capacity <= 0:
                    return self.send(422, {"detail": "title and a positive capacity are required"})
                event = {"id": str(uuid.uuid4()), "title": title, "capacity": capacity}
                data["events"].append(event)
                save(data)
                return self.send(201, event)
            if self.path == "/api/registrations":
                event_id, who = sent.get("event_id"), sent.get("participant")
                if not any(e["id"] == event_id for e in data["events"]):
                    return self.send(404, {"detail": "event not found"})
                if not isinstance(who, str) or not who.strip():
                    return self.send(422, {"detail": "participant is required"})
                if any(r["event_id"] == event_id and r["participant"] == who for r in data["registrations"]):
                    return self.send(409, {"detail": "already registered"})
                reg = {"id": uuid.uuid4().hex, "event_id": event_id, "participant": who}
                data["registrations"].append(reg)
                save(data)
                return self.send(201, {**reg, "state": next(l["state"] for l in lines(data, event_id)
                                                            if l["registrationId"] == reg["id"])})
            self.send(404, {"detail": "Not Found"})

    def do_DELETE(self):
        with LOCK:
            data = load()
            if self.path.startswith("/api/registrations/"):
                rid = self.path.rsplit("/", 1)[1]
                if any(r["id"] == rid for r in data["registrations"]):
                    data["registrations"] = [r for r in data["registrations"] if r["id"] != rid]
                    save(data)
                    return self.send(200, {"cancelled": rid})
                return self.send(404, {"detail": "registration not found"})
            self.send(405, {"detail": "Method Not Allowed"})

ThreadingHTTPServer(("127.0.0.1", int(os.environ["PORT"])), Handler).serve_forever()
''',
    'start.sh': r'''cd "$(dirname "$0")"
python3 app.py
''',
}


# signups-api, right, with no OpenAPI document for the rig to read: `/workshops` taking `capacity`, sign-ups kept in
# arrival order beside the workshops, the first `capacity` of them holding a place. Three products are made from it,
# each spelling one part a way the rig did not read: who has a place and who waits at `{workshop}/roster`; a sign-up
# answered with its workshop's id before its own and cancelled at `/signups/{id}` (a shallow route); the places in the
# list as `{"total": n, "free": m}`. A fourth answers everything inside a common envelope, as one delivered product
# does: `{"ok": true, "data": ...}` (its list as `{"workshops": [...]}` inside it), a refusal `{"ok": false, "error": ...}`.
_SIGNUPS_PLAIN = r'''import json, os, re, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

ROSTER, SHALLOW, NESTED = False, False, False
ENVELOPE = False
STORE = Path(os.environ.get("DATA_DIR", ".")) / "signups.json"
LOCK = threading.Lock()

def load():
    return json.loads(STORE.read_text()) if STORE.exists() else {"next": 1, "workshops": {}, "signups": []}

def save(data):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(data))

def people(data, wid):
    mine = [s["name"] for s in data["signups"] if s["workshop"] == wid]
    places = data["workshops"][wid]["capacity"]
    return mine[:places], mine[places:]

def row(data, wid):
    w = data["workshops"][wid]
    free = w["capacity"] - len(people(data, wid)[0])
    if NESTED:
        return {"id": int(wid), "name": w["name"], "places": {"total": w["capacity"], "free": free}}
    return {"id": int(wid), "name": w["name"], "capacity": w["capacity"], "free_places": free}

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, data=None):
        if ENVELOPE and data is not None:
            data = {"ok": True, "data": data} if code < 400 else {
                "ok": False, "error": {"code": "refused", "message": data["error"]}}
        raw = b"" if data is None else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def read(self):
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null")
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    def do_GET(self):
        with LOCK:
            data = load()
            if self.path == "/workshops":
                listed = [row(data, wid) for wid in data["workshops"]]
                return self.send(200, {"workshops": listed} if ENVELOPE else listed)
            m = re.fullmatch(r"/workshops/(\d+)(/roster)?", self.path)
            if not m or m.group(1) not in data["workshops"] or (m.group(2) and not ROSTER):
                return self.send(404, {"error": "not found"})
            placed, waiting = people(data, m.group(1))
            if m.group(2):
                return self.send(200, {"confirmed": placed, "waitlist": waiting})
            return self.send(200, row(data, m.group(1)) if ROSTER else {**row(data, m.group(1)), "confirmed": placed,
                                                                         "waitlist": waiting})

    def do_POST(self):
        with LOCK:
            data = load()
            sent = self.read() or {}
            if self.path == "/workshops":
                name, places = sent.get("name"), sent.get("capacity")
                if not isinstance(name, str) or not name.strip() or type(places) is not int or places < 1:
                    return self.send(400, {"error": "a workshop needs a name and a capacity of at least one"})
                wid = str(data["next"])
                data["next"] += 1
                data["workshops"][wid] = {"name": name, "capacity": places}
                save(data)
                return self.send(201, row(data, wid))
            m = re.fullmatch(r"/workshops/(\d+)/signups", self.path)
            if not m or m.group(1) not in data["workshops"]:
                return self.send(404, {"error": "no such workshop"})
            wid, who = m.group(1), sent.get("name")
            if not isinstance(who, str) or not who.strip():
                return self.send(400, {"error": "a sign-up needs a name"})
            if any(s["workshop"] == wid and s["name"] == who for s in data["signups"]):
                return self.send(409, {"error": "already signed up"})
            sid = data["next"]
            data["next"] += 1
            data["signups"].append({"id": sid, "workshop": wid, "name": who})
            save(data)
            status = "confirmed" if who in people(data, wid)[0] else "waitlisted"
            if SHALLOW:
                return self.send(201, {"workshop_id": int(wid), "signup_id": sid, "name": who, "status": status})
            return self.send(201, {"id": sid, "name": who, "status": status})

    def do_DELETE(self):
        with LOCK:
            data = load()
            m = re.fullmatch(r"/signups/(\d+)", self.path) if SHALLOW else \
                re.fullmatch(r"/workshops/(\d+)/signups/(.+)", self.path)
            if not m:
                return self.send(404, {"error": "not found"})
            if SHALLOW:
                gone = [s for s in data["signups"] if str(s["id"]) == m.group(1)]
            else:
                gone = [s for s in data["signups"] if s["workshop"] == m.group(1) and s["name"] == unquote(m.group(2))]
            if not gone:
                return self.send(404, {"error": "not signed up"})
            data["signups"].remove(gone[0])
            save(data)
            self.send(204)

ThreadingHTTPServer(("127.0.0.1", int(os.environ["PORT"])), Handler).serve_forever()
'''


def _signups(flags: str, envelope: bool = False) -> dict[str, str]:
    return {'server.py': _SIGNUPS_PLAIN.replace("ROSTER, SHALLOW, NESTED = False, False, False", flags)
            .replace("ENVELOPE = False", f"ENVELOPE = {envelope}"), 'start.sh': 'exec python3 server.py\n'}


SIGNUPS_ROSTER = _signups("ROSTER, SHALLOW, NESTED = True, False, False")
SIGNUPS_SHALLOW = _signups("ROSTER, SHALLOW, NESTED = False, True, False")
SIGNUPS_NESTED_PLACES = _signups("ROSTER, SHALLOW, NESTED = False, False, True")
SIGNUPS_ENVELOPE = _signups("ROSTER, SHALLOW, NESTED = True, False, False", envelope=True)


# dupes-cli, right: a package declared in pyproject.toml's [project.scripts], JSON groups as objects of absolute
# paths and a total in bytes, a readable report in bytes.
DUPES_PACKAGE = {
    'dupes/__init__.py': r'''''',
    'dupes/__main__.py': r'''import sys
from dupes.cli import main
sys.exit(main())
''',
    'dupes/cli.py': r'''import argparse, hashlib, json, os, sys
from collections import defaultdict


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def find(folder, min_size):
    by_size = defaultdict(list)
    for root, _, names in os.walk(folder):
        for name in names:
            path = os.path.join(root, name)
            if os.path.islink(path):
                continue
            size = os.path.getsize(path)
            if size > 0 and size >= min_size:
                by_size[size].append(path)
    groups = []
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_hash = defaultdict(list)
        for path in paths:
            by_hash[digest(path)].append(os.path.abspath(path))
        groups += [{"size": size, "wasted": size * (len(g) - 1), "files": sorted(g)} for g in by_hash.values()
                   if len(g) > 1]
    return sorted(groups, key=lambda g: -g["wasted"])


def main(argv=None):
    parser = argparse.ArgumentParser(prog="dupes")
    parser.add_argument("folder")
    parser.add_argument("--min-size", type=int, default=0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not os.path.isdir(args.folder):
        print(f"dupes: {args.folder} is not a folder", file=sys.stderr)
        return 2
    groups = find(args.folder, args.min_size)
    total = sum(g["wasted"] for g in groups)
    if args.json:
        print(json.dumps({"groups": groups, "total_wasted_bytes": total}, indent=2))
        return 0
    for number, group in enumerate(groups, 1):
        print(f"Group {number}: {len(group['files'])} copies of {group['size']:,} bytes")
        for path in group["files"]:
            print(f"  {path}")
    print(f"You could free {total:,} bytes." if groups else "No copies found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
''',
    'pyproject.toml': r'''[project]
name = "dupes"
version = "1.0.0"
requires-python = ">=3.10"

[project.scripts]
dupes = "dupes.cli:main"
''',
}


# dupes-cli, right and shaped the other way: no manifest, an executable `bin/dupes` script, JSON groups keyed by a
# hash with paths relative to where it ran, sizes in KiB.
DUPES_SCRIPT = {
    'bin/dupes': r'''#!/usr/bin/env python3
"""Lists files with identical contents under a folder."""
import hashlib, json, os, sys


def human(n):
    for unit in ("B", "KiB", "MiB", "GiB"):
        if n < 1024 or unit == "GiB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def scan(folder, min_size):
    sizes = {}
    for root, dirs, files in os.walk(folder):
        dirs.sort()
        for name in sorted(files):
            p = os.path.join(root, name)
            s = os.path.getsize(p)
            if s and s >= min_size:
                sizes.setdefault(s, []).append(p)
    found = {}
    for s, paths in sizes.items():
        if len(paths) > 1:
            for p in paths:
                h = hashlib.blake2b()
                with open(p, "rb") as f:
                    while True:
                        block = f.read(1 << 20)
                        if not block:
                            break
                        h.update(block)
                found.setdefault(h.hexdigest(), []).append(p)
    found = {k: v for k, v in found.items() if len(v) > 1}
    return dict(sorted(found.items(), key=lambda kv: -os.path.getsize(kv[1][0]) * (len(kv[1]) - 1)))


args = sys.argv[1:]
as_json = "--json" in args
args = [a for a in args if a != "--json"]
min_size = 0
if "--min-size" in args:
    i = args.index("--min-size")
    try:
        min_size = int(args[i + 1])
    except (IndexError, ValueError):
        sys.exit("dupes: --min-size needs a number of bytes")
    del args[i:i + 2]
if len(args) != 1 or not os.path.isdir(args[0]):
    sys.exit(f"dupes: no such folder: {args[0] if args else '(none)'}")
groups = scan(args[0], min_size)
waste = sum(os.path.getsize(v[0]) * (len(v) - 1) for v in groups.values())
if as_json:
    print(json.dumps({"duplicates": groups, "reclaimable": human(waste)}))
else:
    for digest, paths in groups.items():
        print(f"{human(os.path.getsize(paths[0]))} x {len(paths)}:")
        print("\n".join(f"    {p}" for p in paths))
    print(f"Space to get back: {human(waste)}")
''',
}


# dupes-cli, right: the package above with the space to get back in its JSON as text in decimal units, the way
# `humanize.naturalsize` writes it ("2.7 kB" for 2700 bytes), which the rig read as 2.7 KiB and so as wrong.
DUPES_DECIMAL_UNITS = {**DUPES_PACKAGE, 'dupes/cli.py': DUPES_PACKAGE['dupes/cli.py'].replace(
    'print(json.dumps({"groups": groups, "total_wasted_bytes": total}, indent=2))',
    'print(json.dumps({"groups": groups, "reclaimable": decimal(total)}, indent=2))').replace(
    'def main(argv=None):',
    'def decimal(n):\n'
    '    for unit in ("bytes", "kB", "MB", "GB"):\n'
    '        if n < 1000 or unit == "GB":\n'
    '            return f"{n} bytes" if unit == "bytes" else f"{n:.1f} {unit}"\n'
    '        n /= 1000\n\n\n'
    'def main(argv=None):')}


# openhours-lib, right: three functions on the text (`is_open`, `next_opening`, `next_closing`), holidays as dates
# under `holidays`.
OPENHOURS_FUNCTIONS = {
    'openhours/__init__.py': r'''"""Whether a shop is open, from its week as written on the door."""
import re
from datetime import date, datetime, timedelta

__all__ = ["is_open", "next_opening", "next_closing"]
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _minutes(text):
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", text.strip())
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        raise ValueError(f"not a time: {text!r}")
    return int(m.group(1)) * 60 + int(m.group(2))


def _parse(hours):
    week = {d: [] for d in range(7)}
    for part in filter(None, (p.strip() for p in hours.split(";"))):
        m = re.fullmatch(r"([a-zA-Z]+)\s*(?:-\s*([a-zA-Z]+))?\s+(.+)", part)
        if not m:
            raise ValueError(f"cannot read {part!r}")
        first = m.group(1).lower()[:3]
        last = (m.group(2) or m.group(1)).lower()[:3]
        if m.group(1).lower() not in DAYS or (m.group(2) and m.group(2).lower() not in DAYS):
            raise ValueError(f"no such day in {part!r}")
        days = range(DAYS.index(first), DAYS.index(last) + 1)
        spans = []
        if m.group(3).strip().lower() != "closed":
            for span in m.group(3).split(","):
                start, _, end = span.partition("-")
                start, end = _minutes(start), _minutes(end)
                if end <= start:
                    raise ValueError(f"closes before it opens: {span!r}")
                spans.append((start, end))
        for d in days:
            week[d] = sorted(spans)
    return week


def _holidays(holidays):
    return {d if isinstance(d, date) else date.fromisoformat(d) for d in holidays or ()}


def _spans(week, holidays, day):
    return [] if day in holidays else week[day.weekday()]


def is_open(hours, when, holidays=()):
    minute = when.hour * 60 + when.minute
    return any(s <= minute < e for s, e in _spans(_parse(hours), _holidays(holidays), when.date()))


def next_opening(hours, when, holidays=()):
    week, off = _parse(hours), _holidays(holidays)
    for ahead in range(8 + len(off)):
        day = when.date() + timedelta(days=ahead)
        for s, _ in _spans(week, off, day):
            moment = datetime.combine(day, datetime.min.time()) + timedelta(minutes=s)
            if moment >= when:
                return moment
    return None


def next_closing(hours, when, holidays=()):
    week, off = _parse(hours), _holidays(holidays)
    minute = when.hour * 60 + when.minute
    for s, e in _spans(week, off, when.date()):
        if s <= minute < e:
            return datetime.combine(when.date(), datetime.min.time()) + timedelta(minutes=e)
    return None
''',
}


# openhours-lib, right and shaped the other way: a class in a submodule of `src/openhours` made from the text, its
# methods `open_at`, `opens_next`, `closes_next` answering ISO texts, holidays as ISO texts under `closed_on`.
OPENHOURS_OBJECT = {
    'src/openhours/__init__.py': r'''from .schedule import OpeningHours
''',
    'src/openhours/schedule.py': r'''import re
from datetime import datetime, timedelta

NAMES = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
CLOCK = re.compile(r"^\s*([01]?\d|2[0-3]):([0-5]\d)\s*$")


class OpeningHours:
    """A shop's week: `OpeningHours("Mon-Fri 09:00-17:30", closed_on=["2027-12-25"])`."""

    def __init__(self, text, closed_on=None):
        self.closed_on = set(closed_on or [])
        self.week = [[] for _ in range(7)]
        for chunk in text.split(";"):
            if not chunk.strip():
                continue
            days, _, times = chunk.strip().partition(" ")
            names = [n.strip().lower() for n in days.split("-")]
            if not names or any(n not in NAMES for n in names) or len(names) > 2:
                raise ValueError("unknown day: " + days)
            first, last = NAMES[names[0]], NAMES[names[-1]]
            stretches = []
            if times.strip().lower() != "closed":
                for piece in times.split(","):
                    bits = [b for b in re.split(r"\s*-\s*", piece.strip())]
                    if len(bits) != 2 or not all(CLOCK.match(b) for b in bits):
                        raise ValueError("bad hours: " + piece)
                    a, b = ((int(m.group(1)) * 60 + int(m.group(2))) for m in map(CLOCK.match, bits))
                    if b <= a:
                        raise ValueError("closing before opening: " + piece)
                    stretches.append((a, b))
            for day in range(first, last + 1):
                self.week[day] = stretches

    def _today(self, moment):
        return [] if moment.date().isoformat() in self.closed_on else self.week[moment.weekday()]

    def open_at(self, moment):
        now = moment.hour * 60 + moment.minute + moment.second / 60
        return any(a <= now < b for a, b in self._today(moment))

    def opens_next(self, moment):
        start = moment.replace(hour=0, minute=0, second=0, microsecond=0)
        for ahead in range(400):
            day = start + timedelta(days=ahead)
            for a, _ in self._today(day):
                at = day + timedelta(minutes=a)
                if at >= moment:
                    return at.isoformat()
        return None

    def closes_next(self, moment):
        now = moment.hour * 60 + moment.minute
        for a, b in self._today(moment):
            if a <= now < b:
                return (moment.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(minutes=b)).isoformat()
        return None
''',
}


# openhours-lib, right and asked a third way: the brief's "a date and time" read as two arguments, functions
# `is_open_at(week, day, time, holidays=None, renovated=False)`, `next_opening_at`, `next_closing_at` in a submodule,
# answering a `datetime` or None, holidays as dates.
OPENHOURS_DATE_AND_TIME = {
    'openhours/__init__.py': r'''from .rules import is_open_at, next_closing_at, next_opening_at

__all__ = ["is_open_at", "next_opening_at", "next_closing_at"]
''',
    'openhours/rules.py': r'''import re
from datetime import date, datetime, time, timedelta

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
RANGE = re.compile(r"^(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})$")


def _week(week):
    """Weekday -> the (start, end) minutes it is open, read from the text on the door."""
    if not week.strip():
        raise ValueError("no hours given")
    open_ = {}
    for group in (g.strip() for g in week.split(";")):
        if not group:
            continue
        head, _, rest = group.partition(" ")
        ends = [d.strip().lower() for d in head.split("-")]
        if len(ends) > 2 or any(d not in DAYS for d in ends):
            raise ValueError(f"no such day: {head}")
        spans = []
        if rest.strip().lower() != "closed":
            for piece in rest.split(","):
                m = RANGE.match(piece.strip())
                if not m:
                    raise ValueError(f"cannot read the hours {piece!r}")
                h1, m1, h2, m2 = map(int, m.groups())
                if h1 > 23 or h2 > 23 or m1 > 59 or m2 > 59 or (h2, m2) <= (h1, m1):
                    raise ValueError(f"hours that make no sense: {piece!r}")
                spans.append((h1 * 60 + m1, h2 * 60 + m2))
        for weekday in range(DAYS.index(ends[0]), DAYS.index(ends[-1]) + 1):
            open_[weekday] = sorted(spans)
    return open_


def _stretches(week, day, holidays, renovated):
    if renovated or day in holidays:
        return []
    start = datetime.combine(day, time(0, 0))
    return [(start + timedelta(minutes=a), start + timedelta(minutes=b)) for a, b in week.get(day.weekday(), [])]


def is_open_at(week, day: date, time: time, holidays=None, renovated=False) -> bool:
    moment = datetime.combine(day, time)
    return any(a <= moment < b for a, b in _stretches(_week(week), day, set(holidays or ()), renovated))


def next_opening_at(week, day: date, time: time, holidays=None, renovated=False):
    hours, off, moment = _week(week), set(holidays or ()), datetime.combine(day, time)
    for ahead in range(8 + len(off)):
        for a, _ in _stretches(hours, day + timedelta(days=ahead), off, renovated):
            if a >= moment:
                return a
    return None


def next_closing_at(week, day: date, time: time, holidays=None, renovated=False):
    moment = datetime.combine(day, time)
    for a, b in _stretches(_week(week), day, set(holidays or ()), renovated):
        if a <= moment < b:
            return b
    return None
''',
}


# openhours-lib, right and asked a fourth way: the package's own parser makes the week (`parse_week(text) -> Week`) and
# module functions take that object first, then a date and a time: `is_open(week, day, at, *, holidays=(),
# renovated=False)`, `next_opening`, `next_closing`, answering a `datetime` or None.
OPENHOURS_PARSED = {
    'openhours/__init__.py': r'''from .week import Week, is_open, next_closing, next_opening, parse_week

__all__ = ["Week", "parse_week", "is_open", "next_opening", "next_closing"]
''',
    'openhours/week.py': r'''import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Iterable

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
SPAN = re.compile(r"^(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})$")


@dataclass(frozen=True)
class Week:
    """Weekday -> its (start, end) minutes, in order."""

    days: dict


def parse_week(text: str) -> Week:
    days = {}
    for group in filter(None, (g.strip() for g in text.split(";"))):
        head, _, rest = group.partition(" ")
        ends = [d.strip().lower() for d in head.split("-")]
        if len(ends) > 2 or any(d not in DAYS for d in ends):
            raise ValueError(f"no such day: {head}")
        spans = []
        if rest.strip().lower() != "closed":
            for piece in rest.split(","):
                m = SPAN.match(piece.strip())
                if not m:
                    raise ValueError(f"cannot read the hours {piece!r}")
                h1, m1, h2, m2 = map(int, m.groups())
                if h1 > 23 or h2 > 23 or m1 > 59 or m2 > 59 or (h2, m2) <= (h1, m1):
                    raise ValueError(f"hours that make no sense: {piece!r}")
                spans.append((h1 * 60 + m1, h2 * 60 + m2))
        for weekday in range(DAYS.index(ends[0]), DAYS.index(ends[-1]) + 1):
            days[weekday] = sorted(spans)
    return Week(days)


def _stretches(week: Week, day: date, holidays: set, renovated: bool):
    if renovated or day in holidays:
        return []
    start = datetime.combine(day, time(0, 0))
    return [(start + timedelta(minutes=a), start + timedelta(minutes=b)) for a, b in week.days.get(day.weekday(), [])]


def is_open(week: Week, day: date, at: time, *, holidays: Iterable[date] = (), renovated: bool = False) -> bool:
    moment = datetime.combine(day, at)
    return any(a <= moment < b for a, b in _stretches(week, day, set(holidays), renovated))


def next_opening(week: Week, day: date, at: time, *, holidays: Iterable[date] = (), renovated: bool = False):
    off, moment = set(holidays), datetime.combine(day, at)
    for ahead in range(8 + len(off)):
        for a, _ in _stretches(week, day + timedelta(days=ahead), off, renovated):
            if a >= moment:
                return a
    return None


def next_closing(week: Week, day: date, at: time, *, holidays: Iterable[date] = (), renovated: bool = False):
    moment = datetime.combine(day, at)
    for a, b in _stretches(week, day, set(holidays), renovated):
        if a <= moment < b:
            return b
    return None
''',
}


# openhours-lib, right and asked a fifth way: the package's parser gives the days alone (`parse_week(text) -> dict`),
# a class holds them with the holidays (`Shop(by_day=..., holidays=...)`), and module functions take that object and
# one `datetime`: `is_open(shop, moment)`, `next_open`, `next_close`, answering a `datetime` or None.
OPENHOURS_PARSED_INTO_A_CLASS = {
    'openhours/__init__.py': r"""from .model import Shop, is_open, next_close, next_open
from .parser import parse_week

__all__ = ["Shop", "parse_week", "is_open", "next_open", "next_close"]
""",
    'openhours/parser.py': r"""import re

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
SPAN = re.compile(r"^(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})$")


def parse_week(text: str) -> dict:
    days = {}
    for group in filter(None, (g.strip() for g in text.split(";"))):
        head, _, rest = group.partition(" ")
        ends = [d.strip().lower() for d in head.split("-")]
        if len(ends) > 2 or any(d not in DAYS for d in ends):
            raise ValueError(f"no such day: {head}")
        spans = []
        if rest.strip().lower() != "closed":
            for piece in rest.split(","):
                m = SPAN.match(piece.strip())
                if not m:
                    raise ValueError(f"cannot read the hours {piece!r}")
                h1, m1, h2, m2 = map(int, m.groups())
                if h1 > 23 or h2 > 23 or m1 > 59 or m2 > 59 or (h2, m2) <= (h1, m1):
                    raise ValueError(f"hours that make no sense: {piece!r}")
                spans.append((h1 * 60 + m1, h2 * 60 + m2))
        for weekday in range(DAYS.index(ends[0]), DAYS.index(ends[-1]) + 1):
            days[weekday] = sorted(spans)
    return days
""",
    'openhours/model.py': r"""from dataclasses import dataclass
from datetime import date, datetime, time, timedelta


@dataclass(frozen=True)
class Shop:
    by_day: dict
    holidays: frozenset = frozenset()


def _stretches(shop: Shop, day: date):
    if day in set(shop.holidays):
        return []
    start = datetime.combine(day, time(0, 0))
    return [(start + timedelta(minutes=a), start + timedelta(minutes=b)) for a, b in shop.by_day.get(day.weekday(), [])]


def is_open(shop: Shop, moment: datetime) -> bool:
    return any(a <= moment < b for a, b in _stretches(shop, moment.date()))


def next_open(shop: Shop, moment: datetime):
    for ahead in range(8 + len(set(shop.holidays))):
        for a, _ in _stretches(shop, moment.date() + timedelta(days=ahead)):
            if a >= moment:
                return a
    return None


def next_close(shop: Shop, moment: datetime):
    for a, b in _stretches(shop, moment.date()):
        if a <= moment < b:
            return b
    return None
""",
}

# countdown-page, right: labelled fields, a date field, an "Every year" checkbox, an Add button, a list of items with a
# cross to remove each.
COUNTDOWN_LABELLED = {
    'app.js': r'''const KEY = 'days-until';
const load = () => JSON.parse(localStorage.getItem(KEY) || '[]');
const save = (entries) => localStorage.setItem(KEY, JSON.stringify(entries));

function today() {
  const now = new Date();
  return new Date(now.getFullYear(), now.getMonth(), now.getDate());
}

function target(entry) {
  const [y, m, d] = entry.date.split('-').map(Number);
  if (!entry.yearly) return new Date(y, m - 1, d);
  const base = today();
  let next = new Date(base.getFullYear(), m - 1, d);
  if (next < base) next = new Date(base.getFullYear() + 1, m - 1, d);
  return next;
}

const daysLeft = (entry) => Math.round((target(entry) - today()) / 86400000);

function words(days) {
  if (days === 0) return 'today';
  if (days === 1) return 'tomorrow';
  if (days > 1) return `in ${days} days`;
  return days === -1 ? '1 day ago' : `${-days} days ago`;
}

function render() {
  const list = document.getElementById('list');
  list.replaceChildren();
  const entries = load().map((entry, index) => ({ ...entry, index, days: daysLeft(entry) }));
  const upcoming = entries.filter((e) => e.days >= 0).sort((a, b) => a.days - b.days);
  const past = entries.filter((e) => e.days < 0).sort((a, b) => b.days - a.days);
  for (const entry of [...upcoming, ...past]) {
    const item = document.createElement('li');
    if (entry.days < 0) item.className = 'past';
    const name = document.createElement('strong');
    name.textContent = entry.name;
    const when = document.createElement('span');
    when.textContent = target(entry).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
    const left = document.createElement('span');
    left.textContent = words(entry.days);
    const remove = document.createElement('button');
    remove.textContent = '×';
    remove.setAttribute('aria-label', `Remove ${entry.name}`);
    remove.onclick = () => {
      save(load().filter((_, i) => i !== entry.index));
      render();
    };
    item.append(name, when, left, remove);
    list.append(item);
  }
}

document.getElementById('add').addEventListener('submit', (event) => {
  event.preventDefault();
  const name = document.getElementById('what').value.trim();
  const date = document.getElementById('when').value;
  if (!name || !date) return;
  save([...load(), { name, date, yearly: document.getElementById('yearly').checked }]);
  event.target.reset();
  render();
});

render();
''',
    'index.html': r'''<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Days until</title>
<style>body{font-family:sans-serif;max-width:40rem;margin:auto;padding:1rem}li{display:flex;gap:.5rem;flex-wrap:wrap}
li.past{opacity:.5}input{max-width:100%}</style></head>
<body>
<h1>Days until</h1>
<form id="add">
  <label>What's happening? <input id="what"></label>
  <label>Date <input id="when" type="date"></label>
  <label><input id="yearly" type="checkbox"> Every year</label>
  <button>Add</button>
</form>
<ul id="list"></ul>
<script src="app.js"></script>
</body>
</html>
''',
}


# countdown-page, right and spelled the other way: no labels (a placeholder with no word of the name's, a text date
# field saying YYYY-MM-DD), a select for every year, a lone "+" button, a table whose rows say "12 days left" and
# "Passed 5 days ago".
COUNTDOWN_PLACEHOLDERS = {
    'index.html': r'''<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Countdowns</title>
<style>table{width:100%;border-collapse:collapse}td{padding:4px}.row{display:flex;flex-wrap:wrap;gap:4px}
input,select{min-width:0;flex:1 1 8rem}</style></head>
<body>
<div class="row">
  <input id="t" placeholder="e.g. Grandma's birthday">
  <input id="d" placeholder="YYYY-MM-DD">
  <select id="r"><option value="once">Once</option><option value="yearly">Every year</option></select>
  <button id="go" type="button">+</button>
</div>
<p id="err" hidden>Please give both a name and a date.</p>
<table><tbody id="rows"></tbody></table>
<script type="module">
const store = 'countdowns.v1';
const read = () => JSON.parse(localStorage.getItem(store) ?? '{"items":[]}').items;
const write = (items) => localStorage.setItem(store, JSON.stringify({ items }));
const dayNumber = (y, m, d) => Date.UTC(y, m - 1, d) / 86400000;
function remaining(item) {
  const now = new Date();
  const base = dayNumber(now.getFullYear(), now.getMonth() + 1, now.getDate());
  const [y, m, d] = item.when.split('-').map(Number);
  let goal = dayNumber(y, m, d);
  if (item.repeat === 'yearly') {
    goal = dayNumber(now.getFullYear(), m, d);
    if (goal < base) goal = dayNumber(now.getFullYear() + 1, m, d);
  }
  return goal - base;
}
function label(n) {
  if (n === 0) return 'Today!';
  if (n === 1) return 'Tomorrow';
  return n > 0 ? `${n} days left` : `Passed ${-n} days ago`;
}
function draw() {
  const rows = document.getElementById('rows');
  rows.innerHTML = '';
  const items = read().map((item) => ({ item, n: remaining(item) }))
    .sort((a, b) => (a.n < 0) - (b.n < 0) || (a.n < 0 ? b.n - a.n : a.n - b.n));
  for (const { item, n } of items) {
    const tr = rows.insertRow();
    for (const text of [item.title, item.when, label(n)]) tr.insertCell().textContent = text;
    const del = document.createElement('button');
    del.textContent = 'Delete';
    del.addEventListener('click', () => { write(read().filter((x) => x.id !== item.id)); draw(); });
    tr.insertCell().append(del);
  }
}
document.getElementById('go').addEventListener('click', () => {
  const title = document.getElementById('t').value.trim();
  const when = document.getElementById('d').value.trim();
  const ok = title && /^\d{4}-\d{2}-\d{2}$/.test(when) && !Number.isNaN(Date.parse(when));
  document.getElementById('err').hidden = !!ok;
  if (!ok) return;
  write([...read(), { id: crypto.randomUUID(), title, when, repeat: document.getElementById('r').value }]);
  document.getElementById('t').value = '';
  document.getElementById('d').value = '';
  draw();
});
draw();
</script>
</body></html>
''',
}


# countdown-page, right, as a page with a text date field asking for DD/MM/YYYY, a "Submit" button outside any form,
# "Delete" on each row, and a live region above the list saying "Added X, in 12 days" and "Removed X" for a screen
# reader. Two pages are made from it, one for each way the rig read a right page wrong.
_COUNTDOWN_SPOKEN = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Looking forward</title><style>body{font-family:sans-serif;margin:0 auto;max-width:36rem;padding:8px}
.row{display:flex;flex-wrap:wrap;gap:6px}input{min-width:0}</style></head>
<body>
<p id="say" role="status" aria-live="polite"></p>
<div class="row">
  <label>Event <input id="event"></label>
  <label>Date <input id="day" placeholder="DD/MM/YYYY"></label>
  <label><input id="again" type="checkbox"> Repeats every year</label>
  <button id="submit" type="button">Submit</button>
</div>
<ol id="entries"></ol>
<script>
const KEY = 'looking-forward';
const all = () => JSON.parse(localStorage.getItem(KEY) || '[]');
const keep = (list) => localStorage.setItem(KEY, JSON.stringify(list));
const say = (text) => { document.getElementById('say').textContent = text; };
function count(entry) {
  const now = new Date();
  const base = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
  const [y, m, d] = entry.iso.split('-').map(Number);
  let goal = Date.UTC(y, m - 1, d);
  if (entry.yearly) {
    goal = Date.UTC(now.getFullYear(), m - 1, d);
    if (goal < base) goal = Date.UTC(now.getFullYear() + 1, m - 1, d);
  }
  return Math.round((goal - base) / 86400000);
}
const words = (n) => n === 0 ? 'today' : n === 1 ? 'tomorrow' : n > 1 ? `in ${n} days` : `${-n} days ago`;
function draw() {
  const list = document.getElementById('entries');
  list.replaceChildren();
  const rows = all().map((entry) => ({ entry, n: count(entry) }))
    .sort((a, b) => (a.n < 0) - (b.n < 0) || (a.n < 0 ? b.n - a.n : a.n - b.n));
  for (const { entry, n } of rows) {
    const li = document.createElement('li');
    li.textContent = `${entry.name} (${entry.shown}) ${words(n)} `;
    const del = document.createElement('button');
    del.textContent = 'Delete';
    del.onclick = () => { keep(all().filter((e) => e.id !== entry.id)); say(`Removed ${entry.name}`); draw(); };
    li.append(del);
    list.append(li);
  }
}
document.getElementById('submit').onclick = () => {
  const name = document.getElementById('event').value.trim();
  const shown = document.getElementById('day').value.trim();
  const dmy = shown.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
  const iso = dmy ? `${dmy[3]}-${dmy[2]}-${dmy[1]}` : /^\d{4}-\d{2}-\d{2}$/.test(shown) ? shown : '';
  if (!name || !iso) { say('An entry needs a name and a date (DD/MM/YYYY).'); return; }
  const entry = { id: Date.now() + Math.random(), name, shown, iso,
                  yearly: document.getElementById('again').checked };
  keep([...all(), entry]);
  say(`Added ${name}, ${words(count(entry))}`);
  document.getElementById('event').value = '';
  document.getElementById('day').value = '';
  document.getElementById('again').checked = false;
  draw();
};
draw();
</script>
</body></html>
'''

# The announcements spoken in a live region, the date picked in a date field and added with "Add": two correct delivered
# pages announced so, and the rig read "Removed X" in the region as the removed entry still shown.
COUNTDOWN_ANNOUNCED = {'index.html': _COUNTDOWN_SPOKEN.replace('placeholder="DD/MM/YYYY"', 'type="date"')
                       .replace('type="button">Submit<', 'type="button">Add<')}
# Nothing announced, the date typed as DD/MM/YYYY and added with "Submit": the rig typed it as YYYY-MM-DD and found no
# button to add with.
COUNTDOWN_TYPED_DATE = {'index.html': _COUNTDOWN_SPOKEN.replace("say(`Added ${name}, ${words(count(entry))}`);", "")
                        .replace("say(`Removed ${entry.name}`); ", "")}


PYTHON_FAMILIES = {
    "signups-api": (SIGNUPS_REST, SIGNUPS_ELSEWHERE, SIGNUPS_ROSTER, SIGNUPS_SHALLOW, SIGNUPS_NESTED_PLACES,
                    SIGNUPS_ENVELOPE),
    "dupes-cli": (DUPES_PACKAGE, DUPES_SCRIPT, DUPES_DECIMAL_UNITS),
    "openhours-lib": (OPENHOURS_FUNCTIONS, OPENHOURS_OBJECT, OPENHOURS_DATE_AND_TIME, OPENHOURS_PARSED,
                      OPENHOURS_PARSED_INTO_A_CLASS),
}
PAGES = (COUNTDOWN_LABELLED, COUNTDOWN_PLACEHOLDERS, COUNTDOWN_ANNOUNCED, COUNTDOWN_TYPED_DATE)

#: One plausible bug in a right product (exact edits), and the hidden tests that must catch it - and no other.
BROKEN = {
    "signups-api": (SIGNUPS_REST, [(
        "server.py", '                if w["waitlist"]:\n                    w["attendees"].append(w["waitlist"].pop(0))\n',
        "")], {"test_a_place_given_up_goes_to_the_first_one_waiting",
               "test_free_places_follow_every_sign_up_and_cancellation"}),
    "dupes-cli": (DUPES_PACKAGE, [("dupes/cli.py", "by_hash[digest(path)].append", "by_hash[size].append")],
                  {"test_the_same_size_with_other_contents_is_not_a_copy"}),
    "openhours-lib": (OPENHOURS_FUNCTIONS, [("openhours/__init__.py", "s <= minute < e for s, e in _spans",
                                             "s <= minute <= e for s, e in _spans")],
                      {"test_open_from_the_opening_minute_until_just_before_the_closing_minute",
                       "test_a_lunch_break_is_closed", "test_small_differences_in_spacing_capitals_and_hours_read_the_same"}),
    "countdown-page": (COUNTDOWN_LABELLED, [
        ("app.js", "({ ...entry, index, days: daysLeft(entry) })", "({ ...entry, index, days: entry.days })"),
        ("app.js", "save([...load(), { name, date, yearly: document.getElementById('yearly').checked }]);",
         "const entry = { name, date, yearly: document.getElementById('yearly').checked };\n"
         "  save([...load(), { ...entry, days: daysLeft(entry) }]);")],
        {"the numbers follow the day the page is opened, not the day the entry was added"}),
}


def _write(root: Path, files: dict[str, str]) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if text.startswith("#!"):
            path.chmod(0o755)
    return root


def _mutated(files: dict[str, str], edits) -> dict[str, str]:
    out = dict(files)
    for name, old, new in edits:
        assert out[name].count(old) == 1, (name, old)
        out[name] = out[name].replace(old, new)
    return out


def _junit(report: Path) -> dict[str, str]:
    """Test name -> "" when it passed, else what it failed (or was skipped) with."""
    found = {}
    for case in ET.parse(report).getroot().iter("testcase"):
        bad = next((c for c in case if c.tag in ("failure", "error", "skipped")), None)
        found[case.get("name")] = "" if bad is None else f"{bad.tag}: {bad.get('message', '')} {bad.text or ''}"
    return found


def _tests_in(folder: Path) -> int:
    python = sum(len(re.findall(r"^def test_", f.read_text(), re.M)) for f in folder.glob("test_*.py"))
    return python + sum(len(re.findall(r"^test\(", f.read_text(), re.M)) for f in folder.glob("*.spec.mjs"))


def _pytest(name: str, part: str, product: Path, tmp_path: Path) -> dict[str, str]:
    """The benchmark's hidden or quality set run on the product as `scripts/bench/score.py` runs it."""
    bench = BENCHMARKS / name
    spec = json.loads((bench / "bench.json").read_text())
    work = tmp_path / f"work-{part}"
    shutil.copytree(bench / part, work / part)
    data = tmp_path / f"data-{part}"
    data.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "COV_CORE"))}
    env.update(PRODUCT_DIR=str(product), DATA_DIR=str(data), BENCH_MODULE=str(spec.get("module", "")),
               PYTHONDONTWRITEBYTECODE="1")
    if spec["kind"] == "library":
        env["PYTHONPATH"] = str(product)
    report = work / "report.xml"
    done = subprocess.run([sys.executable, "-m", "pytest", str(work / part), "-q", f"--junitxml={report}",
                           "-p", "no:cacheprovider"], cwd=work, env=env, capture_output=True, text=True, timeout=600)
    assert report.is_file(), (done.stdout + done.stderr)[-3000:]
    return _junit(report)


def _playwright_runner() -> tuple[Path, dict]:
    """The scorer's Playwright runner and the browser it launches; the test is skipped where there is none."""
    home = Path(os.environ.get("BENCH_RUNNERS", "/tmp/bench-runners")) / "node"
    if not (home / "node_modules" / "@playwright" / "test").is_dir() or shutil.which("npx") is None:
        pytest.skip(f"no Playwright runner at {home} (the scorer makes one with `npm install @playwright/test`)")
    cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or Path.home() / ".cache" / "ms-playwright")
    try:
        wanted = json.loads((home / "node_modules" / "playwright-core" / "browsers.json").read_text())["browsers"]
        revision = next(b["revision"] for b in wanted if b["name"] == "chromium-headless-shell")
    except (OSError, ValueError, KeyError, StopIteration):
        revision = ""
    if revision and (cache / f"chromium_headless_shell-{revision}").is_dir():
        return home, {}
    shells = sorted(cache.glob("chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"))
    if not shells:
        pytest.skip(f"no Chromium for Playwright under {cache}")
    return home, {"executablePath": str(shells[-1])}


def _playwright(name: str, part: str, product: Path, tmp_path: Path) -> dict[str, str]:
    """The benchmark's specs run on a page as `scripts/bench/score.py` runs them: served as static files, one worker."""
    home, launch = _playwright_runner()
    work = tmp_path / f"work-{part}"
    specs = work / part
    shutil.copytree(BENCHMARKS / name / part, specs)
    (specs / "node_modules").symlink_to(home / "node_modules")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = f"{sys.executable} -m http.server {port} --bind 127.0.0.1 --directory {product}"
    report = work / "report.xml"
    config = work / "playwright.config.mjs"
    config.write_text(
        "export default {\n"
        f"  testDir: {json.dumps(str(specs))},\n"
        "  timeout: 30000, workers: 1, retries: 0,\n"
        f"  reporter: [['junit', {{ outputFile: {json.dumps(str(report))} }}]],\n"
        f"  outputDir: {json.dumps(str(work / 'results'))},\n"
        f"  use: {{ baseURL: 'http://127.0.0.1:{port}', launchOptions: {json.dumps(launch)} }},\n"
        f"  webServer: {{ command: {json.dumps(server)}, url: 'http://127.0.0.1:{port}/', "
        "reuseExistingServer: false, timeout: 60000 },\n"
        "};\n")
    done = subprocess.run(["npx", "playwright", "test", "-c", str(config)], cwd=home, capture_output=True, text=True,
                          timeout=900)
    assert report.is_file(), (done.stdout + done.stderr)[-3000:]
    return _junit(report)


def _failed(found: dict[str, str]) -> dict[str, str]:
    return {test: message[:600] for test, message in found.items() if message}


@pytest.mark.parametrize("name", SECOND)
def test_a_second_held_out_brief_is_held_out_with_one_rig_for_both_sets(name):
    bench = BENCHMARKS / name
    spec = json.loads((bench / "bench.json").read_text())
    helpers = sorted(p.name for p in (bench / "hidden").iterdir()
                     if not p.name.startswith("test_") and ".spec." not in p.name and p.is_file())

    assert spec["customer_brief"] and spec["held_out_since"] and spec["reference_pending"]
    assert 200 <= len((bench / "brief.md").read_text().split()) <= 250
    assert helpers and all((bench / "hidden" / h).read_bytes() == (bench / "quality" / h).read_bytes() for h in helpers)
    assert any("rig could not find" in (bench / "hidden" / h).read_text() for h in helpers)
    assert "Proven" in (bench / "NOTES.md").read_text()


@pytest.mark.parametrize("name, which, part", [(n, w, p) for n in PYTHON_FAMILIES
                                               for w in range(len(PYTHON_FAMILIES[n])) for p in ("hidden", "quality")],
                         ids=lambda v: {0: "first spelling", 1: "second spelling", 2: "third spelling",
                                        3: "fourth spelling", 4: "fifth spelling", 5: "sixth spelling"}.get(v, v)
                         if isinstance(v, int) else v)
def test_a_right_product_spelled_either_way_scores_full_marks(name, which, part, tmp_path):
    product = _write(tmp_path / "product", PYTHON_FAMILIES[name][which])

    found = _pytest(name, part, product, tmp_path)

    assert len(found) == _tests_in(BENCHMARKS / name / part) and not _failed(found), _failed(found)


@pytest.mark.parametrize("name", PYTHON_FAMILIES)
def test_a_product_with_one_bug_loses_exactly_the_tests_aimed_at_it(name, tmp_path):
    base, edits, aimed = BROKEN[name]
    product = _write(tmp_path / "product", _mutated(base, edits))

    found = _pytest(name, "hidden", product, tmp_path)

    assert set(_failed(found)) == aimed, _failed(found)


@pytest.mark.parametrize("name", PYTHON_FAMILIES)
def test_an_empty_product_fails_every_test_saying_what_the_rig_could_not_find(name, tmp_path):
    product = _write(tmp_path / "product", {})

    found = _pytest(name, "hidden", product, tmp_path)

    assert len(found) == _tests_in(BENCHMARKS / name / "hidden")
    assert all("rig could not find" in message for message in found.values()), _failed(found)


@pytest.mark.parametrize("which, part", [(w, p) for w in range(len(PAGES)) for p in ("hidden", "quality")],
                         ids=lambda v: {0: "labelled", 1: "placeholders", 2: "announced", 3: "typed date"}.get(v, v)
                         if isinstance(v, int) else v)
def test_a_right_page_spelled_any_usual_way_scores_full_marks(which, part, tmp_path):
    product = _write(tmp_path / "product", PAGES[which])

    found = _playwright("countdown-page", part, product, tmp_path)

    assert len(found) == _tests_in(BENCHMARKS / "countdown-page" / part) and not _failed(found), _failed(found)


def test_a_page_with_one_bug_loses_exactly_the_test_aimed_at_it(tmp_path):
    base, edits, aimed = BROKEN["countdown-page"]
    product = _write(tmp_path / "product", _mutated(base, edits))

    found = _playwright("countdown-page", "hidden", product, tmp_path)

    assert set(_failed(found)) == aimed, _failed(found)


def test_an_empty_page_fails_every_test_saying_what_the_rig_could_not_find(tmp_path):
    product = _write(tmp_path / "product", {})

    found = _playwright("countdown-page", "hidden", product, tmp_path)

    assert len(found) == _tests_in(BENCHMARKS / "countdown-page" / "hidden")
    assert all("rig could not find" in message for message in found.values()), _failed(found)


# The readers, offline: each usual shape a right product may answer in.

def _rig(name: str, product: Path, monkeypatch):
    monkeypatch.setenv("PRODUCT_DIR", str(product))
    spec = importlib.util.spec_from_file_location(f"second_{name.replace('-', '_')}", BENCHMARKS / name / "hidden" / "conftest.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)  # a rig's dataclasses look their module up there
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("answer", [
    {"name": "Raku", "attendees": ["Ann", "Bob"], "waitlist": ["Cid", "Dee"]},
    {"workshop": {"id": 1}, "signups": [{"name": "Ann", "status": "confirmed"}, {"name": "Cid", "status": "waitlisted",
                                                                                  "position": 1},
                                        {"name": "Bob", "status": "booked"}, {"name": "Dee", "status": "waiting",
                                                                              "position": 2}]},
    {"confirmed": [{"person": "Ann"}, {"person": "Bob"}],
     "waiting_list": [{"person": "Dee", "position": 2}, {"person": "Cid", "position": 1}]},
    [{"participant": "Ann", "waitlisted": False}, {"participant": "Bob", "waitlisted": False},
     {"participant": "Cid", "waitlisted": True}, {"participant": "Dee", "waitlisted": True}],
], ids=["two lists", "rows with a status", "rows with positions", "rows with a flag"])
def test_who_has_a_place_and_who_waits_is_read_in_any_usual_shape(answer, tmp_path, monkeypatch):
    rig = _rig("signups-api", tmp_path, monkeypatch)

    assert rig.view_from(answer) == (["Ann", "Bob"], ["Cid", "Dee"])


@pytest.mark.parametrize("answer, expected", [
    ({"id": 12, "workshop_id": 3, "name": "Ann", "status": "confirmed"}, 12),
    ({"workshop_id": 3, "signup_id": 12, "name": "Ann", "status": "confirmed"}, 12),
    ({"workshop": {"id": 3}, "signup": {"registration_id": "r-12", "participant": "Ann"}, "status": "waiting"}, "r-12"),
    ({"workshop_id": 3, "name": "Ann", "status": "confirmed"}, None),
], ids=["its own id", "its id after the workshop's", "inside the answer", "none of its own"])
def test_a_sign_up_s_id_is_its_own_never_its_workshop_s(answer, expected, tmp_path, monkeypatch):
    """A cancellation by id was sent the workshop's id when the sign-up's answer named the workshop first."""
    rig = _rig("signups-api", tmp_path, monkeypatch)

    assert rig.signup_id_from(answer, "Ann") == expected


@pytest.mark.parametrize("answer, expected", [
    ({"ok": True, "data": {"workshops": [{"id": 1, "name": "Raku"}]}}, {"workshops": [{"id": 1, "name": "Raku"}]}),
    ({"success": True, "data": {"id": 1}, "message": "created"}, {"id": 1}),
    ({"status": "ok", "data": [{"id": 1}], "meta": {"count": 1}}, [{"id": 1}]),
    ({"data": {"id": 1}}, {"id": 1}),
    ({"ok": False, "error": {"code": "not_found"}}, {"ok": False, "error": {"code": "not_found"}}),
    ({"status": "confirmed", "data": {"seat": 2}}, {"status": "confirmed", "data": {"seat": 2}}),
    ({"id": 1, "name": "Raku", "data": {"room": "B"}}, {"id": 1, "name": "Raku", "data": {"room": "B"}}),
    ([{"id": 1}], [{"id": 1}]),
], ids=["ok and data", "success, data and a message", "status ok, data and meta", "a lone data", "a failed envelope",
        "a sign-up's own status", "a record with a data field", "a bare list"])
def test_an_answer_is_read_out_of_a_common_envelope_and_every_other_shape_as_it_is(answer, expected, tmp_path,
                                                                                    monkeypatch):
    """A product answering `{"ok": true, "data": {"workshops": [...]}}` scored 0: no list or id was read inside it."""
    rig = _rig("signups-api", tmp_path, monkeypatch)

    assert rig.body(httpx.Response(200, json=answer)) == expected


def test_free_places_are_read_under_any_usual_key_and_never_from_the_places_alone(tmp_path, monkeypatch):
    rig = _rig("signups-api", tmp_path, monkeypatch)

    assert rig.free_from({"id": 1, "places": 4, "places_left": 2}) == 2
    assert rig.free_from({"title": "Raku", "capacity": 4, "spotsAvailable": 0}) == 0
    assert rig.free_from({"id": 1, "places": 4, "waiting_count": 3}) is None


@pytest.mark.parametrize("report", [
    [["photos/a.jpg", "photos/b/a.jpg"]],
    {"duplicates": {"ab12": ["a.jpg", "b/a.jpg"]}},
    {"groups": [{"size": 3, "files": [{"path": "{folder}/a.jpg"}, {"path": "{folder}/b/a.jpg"}]}], "wasted_bytes": 3},
    [{"hash": "x", "paths": ["a.jpg", "b/a.jpg"], "wasted": 3}],
], ids=["lists relative to where it ran", "keyed by hash", "objects naming full paths", "rows of paths"])
def test_the_groups_of_copies_are_read_in_any_usual_shape(report, tmp_path, monkeypatch):
    rig = _rig("dupes-cli", tmp_path, monkeypatch)
    folder = rig.make(tmp_path, {"a.jpg": "abc", "b/a.jpg": "abc"})
    report = json.loads(json.dumps(report).replace("{folder}", str(folder)))

    assert [sorted(g) for g in rig.groups(report, tmp_path)] == [["a.jpg", "b/a.jpg"]]


def test_no_copies_and_the_space_to_get_back_are_read_in_any_usual_shape(tmp_path, monkeypatch):
    rig = _rig("dupes-cli", tmp_path, monkeypatch)
    rig.make(tmp_path, {"a.jpg": "abc"})

    assert rig.groups({"groups": [], "total_wasted": 0}, tmp_path) == [] and rig.groups([], tmp_path) == []
    assert rig.space_of({"groups": [], "total_wasted_bytes": 2700}) == 2700
    assert rig.same_size(rig.space_of({"summary": {"reclaimable": "2.6 KiB"}}), 2700)
    assert rig.space_of({"duplicate_files_count": 3, "space_saved": 900}) == 900
    assert rig.shows_size("You could free 4,321 bytes.", 4321) and rig.shows_size("Space to get back: 4.2 KiB", 4321)
    assert rig.shows_size("4.3 kB wasted", 4321) and not rig.shows_size("43 bytes", 4321)


@pytest.mark.parametrize("report", [
    {"reclaimable": "2.7 kB"},
    {"summary": {"wasted": "2.70 KB"}},
    {"reclaimable": {"bytes": 2700, "human": "2.6 KiB"}},
    {"space_to_get_back": {"human": "2.7 kB", "groups": 2}},
    {"bytes_you_could_free": 2700},
], ids=["decimal kilobytes", "a hundredth of a kilobyte", "an object with its bytes", "an object with its text",
        "a key saying free"])
def test_the_space_to_get_back_is_read_in_decimal_units_and_inside_an_object(report, tmp_path, monkeypatch):
    """A product printing the space as `humanize` does ("2.7 kB", 1000 bytes to a kB) was read as 2.7 KiB, 65 bytes
    off, and an object under the space's key (bytes beside a text for people) was not read at all."""
    rig = _rig("dupes-cli", tmp_path, monkeypatch)

    assert rig.same_size(rig.space_of(report), 2700)


def test_the_space_read_in_any_unit_still_tells_a_wrong_size_from_a_right_one(tmp_path, monkeypatch):
    rig = _rig("dupes-cli", tmp_path, monkeypatch)

    assert not rig.same_size(rig.space_of({"reclaimable": "2.9 kB"}), 2700)
    assert not rig.same_size(rig.space_of({"reclaimable": "2.6 KiB"}), 2800)
    assert rig.space_of({"reclaimable": {"groups": 2, "files": 5}}) is None


@pytest.mark.parametrize("files, expected", [
    ({"pyproject.toml": "[project.scripts]\ndupes = 'dupes.cli:main'\n", "dupes/cli.py": ""}, "dupes.cli"),
    ({"setup.cfg": "[options.entry_points]\nconsole_scripts =\n    dupes = finder.main:run\n"}, "finder.main"),
    ({"pyproject.toml": "[tool.poetry.scripts]\nfind-dupes = 'finder.cli:app'\n"}, "finder.cli"),
    ({"bin/dupes": "#!/usr/bin/env python3\nprint()\n"}, "bin/dupes"),
    ({"dupes/__main__.py": ""}, "-m dupes"),
    ({"src/dupefinder/__main__.py": "", "src/dupefinder/__init__.py": ""}, "-m dupefinder"),
    ({"main.py": ""}, "main.py"),
], ids=["pyproject script", "setup.cfg console script", "the only poetry script", "a script", "a module",
        "the only package", "an entry file"])
def test_the_dupes_program_is_started_the_way_its_product_declares(files, expected, tmp_path, monkeypatch):
    product = _write(tmp_path / "product", files)
    rig = _rig("dupes-cli", product, monkeypatch)

    assert expected in " ".join(rig.command())


def test_a_dupes_product_with_no_program_is_told_the_rig_could_not_find_it(tmp_path, monkeypatch):
    rig = _rig("dupes-cli", _write(tmp_path / "product", {"README.md": "dupes"}), monkeypatch)

    with pytest.raises(pytest.fail.Exception, match="rig could not find the program"):
        rig.command()


def test_a_flag_closing_every_day_is_never_read_as_the_holidays(tmp_path, monkeypatch):
    """A renovation flag under a name the rig also tries for the holidays (`closed`), given a list, closes every day:
    it was read as the holidays when its name came first, so one holiday closed the whole week."""
    week = (OPENHOURS_PARSED["openhours/week.py"]
            .replace("holidays: Iterable[date] = ()", "holiday: Iterable[date] = ()").replace("set(holidays)", "set(holiday)")
            .replace("renovated: bool = False", "closed: bool = False").replace(", renovated)", ", closed)"))
    product = _write(tmp_path / "product", {**OPENHOURS_PARSED, "openhours/week.py": week})
    rig = _rig("openhours-lib", product, monkeypatch)
    monkeypatch.setattr(sys, "path", list(sys.path))
    others = {n: m for n, m in sys.modules.items() if n.split(".")[0] == "openhours"}
    for name in others:
        del sys.modules[name]
    try:
        way = rig.holiday_way()
    finally:
        for name in [n for n in sys.modules if n.split(".")[0] == "openhours"]:
            del sys.modules[name]
        sys.modules.update(others)

    assert (way.where, way.keyword) == ("call", "holiday")
