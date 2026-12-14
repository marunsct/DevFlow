"""Runs the program the way its brief says (`hours <file>`, `--client`, `--month`, `--json`) and reads its report.

The brief asks for a Node.js command installed with `npm link`, so the program is what `npm link` would install: the
`hours` entry of `package.json`'s `bin` (or its only entry), else a usual entry file (`bin/hours.js`, `cli.js`,
`index.js`, ...), run with `node` as its own process in a directory of its own. When the product declares packages and
ships none, they are installed first (`npm install --omit=dev`); when its entry is a build's output that is not there,
it is built (`npm install`, `npm run build`), as a person checking it out would.

The brief names the options and nothing about the JSON's shape or the readable report's layout. So the JSON is read
in any of the usual shapes: the clients as an object keyed by their names or an array of objects each naming its
client, at the top or inside a wrapper; a client's hours as a number of hours (under the usual keys, else any key
naming hours), a number under a key naming minutes, or text such as `2:30`, `2h 30m` or `2.5h`; the total under the
usual spellings (or a key saying total, grand, overall or all together with hours, minutes, time or duration) at the
shallowest level outside the clients. The readable report is held only to what a reader looks for in it: the clients'
names and their hours, as decimals (rounded to one place or more) or as hours and minutes.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import pytest

PRODUCT = Path(os.environ["PRODUCT_DIR"])
PROGRAM = "hours"

#: A log with three clients over two months, notes and an empty line: acme 6.75 h, birchwood 2 h, cobalt 1.75 h.
LOG = (
    "2026-11-03 09:15-11:45 acme logo drafts\n"
    "2026-11-03 13:00-14:30 birchwood call about the menu\n"
    "2026-11-04 10:00-11:15 acme colour changes\n"
    "# invoiced birchwood for october on the 1st\n"
    "\n"
    "2026-11-05 08:30-09:00 birchwood menu proofs\n"
    "2026-12-01 14:00-17:00 acme new brochure\n"
    "2026-12-02 09:00-10:45 cobalt first meeting\n"
)
CLIENTS = ("acme", "birchwood", "cobalt")
ALL = {"acme": 6.75, "birchwood": 2.0, "cobalt": 1.75}
NOVEMBER = {"acme": 3.75, "birchwood": 2.0}
DECEMBER = {"acme": 3.0, "cobalt": 1.75}

_ENTRY_FILES = tuple(f"{folder}{name}{ext}" for folder in ("bin/", "", "src/") for name in (PROGRAM, "cli", "index", "main")
                     for ext in (".js", ".mjs", ".cjs", ".ts", ""))
_CLIENT_KEYS = ("client", "name", "customer", "key", "label", "id")
_HOURS_KEYS = ("hours", "totalhours", "hourstotal", "total", "sum", "duration", "worked", "time", "value", "amount")
_MINUTES_KEYS = ("minutes", "totalminutes", "minutestotal", "mins", "durationminutes")
_TOTAL_KEYS = ("total", "totalhours", "hourstotal", "grandtotal", "overall", "overalltotal", "sum", "all", "allhours",
               "hours", "totaltime", "totalminutes", "minutestotal", "minutes")
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def norm(key) -> str:
    return re.sub(r"[^a-z0-9]", "", str(key).lower())


def _manifest() -> dict:
    try:
        data = json.loads((PRODUCT / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _declared_entries(manifest: dict) -> list[str]:
    bin_ = manifest.get("bin")
    if isinstance(bin_, str):
        return [bin_]
    if isinstance(bin_, dict):
        return ([bin_[PROGRAM]] if isinstance(bin_.get(PROGRAM), str) else []) + [
            v for v in bin_.values() if isinstance(v, str)]
    return []


def _npm(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["npm", *args, "--no-audit", "--no-fund"], cwd=PRODUCT, capture_output=True, text=True,
                          timeout=600)


@lru_cache(maxsize=1)
def entry() -> str:
    """The file `node` runs: what `npm link` would install as `hours`, else a usual entry file."""
    manifest = _manifest()
    declared = _declared_entries(manifest)
    if manifest.get("dependencies") and not (PRODUCT / "node_modules").is_dir():
        _npm("install", "--omit=dev")
    if declared and not (PRODUCT / declared[0]).is_file() and "build" in (manifest.get("scripts") or {}):
        _npm("install")
        subprocess.run(["npm", "run", "build"], cwd=PRODUCT, capture_output=True, text=True, timeout=600)
    for candidate in [*declared, *_ENTRY_FILES, str(manifest.get("main") or "")]:
        if candidate and (PRODUCT / candidate).is_file():
            return str((PRODUCT / candidate).resolve())
    pytest.fail(f"no program to run: package.json names no bin entry that exists, and none of {_ENTRY_FILES} is there")


def run(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    if shutil.which("node") is None:
        pytest.fail("node is not installed where the tests run")
    done = subprocess.run(["node", entry(), *args], cwd=cwd, capture_output=True, text=True, timeout=60,
                          env={**os.environ, "NO_COLOR": "1", "FORCE_COLOR": "0"})
    done.stdout, done.stderr = _ANSI.sub("", done.stdout), _ANSI.sub("", done.stderr)
    return done


def write(tmp_path: Path, text: str | bytes, name: str = "hours.txt") -> str:
    path = tmp_path / name
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")
    return str(path)


def report_json(tmp_path: Path, text: str, *options: str):
    done = run(write(tmp_path, text), *options, "--json", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    return json.loads(done.stdout)


def hours_value(value, key: str = "") -> float | None:
    """Hours from a number (minutes when its key says so), a numeric text, or text such as `2:30` or `2h 30m`."""
    if isinstance(value, bool):
        return None
    minutes = any(w in key for w in ("minute", "mins"))
    if isinstance(value, (int, float)):
        return float(value) / 60 if minutes else float(value)
    if isinstance(value, str):
        text = value.strip()
        clock = re.fullmatch(r"(\d+):(\d{1,2})(?::\d{2})?", text)
        if clock:
            return int(clock.group(1)) + int(clock.group(2)) / 60
        spelled = re.fullmatch(r"(?:(\d+)\s*h\w*)?\s*(?:(\d+)\s*m\w*)?", text)
        if spelled and (spelled.group(1) or spelled.group(2)):
            return int(spelled.group(1) or 0) + int(spelled.group(2) or 0) / 60
        decimal = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(?:h|hrs?|hours?)\.?", text, re.IGNORECASE)
        if decimal:
            return float(decimal.group(1))
        try:
            number = float(text)
        except ValueError:
            return None
        return number / 60 if minutes else number
    return None


def _hours_in(row: dict) -> float | None:
    """A client's hours from its part of the report: the first usual key holding a duration, else the first key naming
    hours or minutes that holds one (`hoursWorked`, `worked_minutes`)."""
    lowered = {norm(k): v for k, v in row.items()}
    for key in (*_HOURS_KEYS, *_MINUTES_KEYS):
        if key in lowered and hours_value(lowered[key], key) is not None:
            return hours_value(lowered[key], key)
    return next((hours_value(v, k) for k, v in lowered.items()
                 if any(w in k for w in ("hour", "minute", "mins")) and "rate" not in k
                 and hours_value(v, k) is not None), None)


def _a_total_key(key: str) -> bool:
    return key in _TOTAL_KEYS or (any(w in key for w in ("total", "grand", "overall", "all"))
                                  and any(w in key for w in ("hour", "minute", "mins", "time", "duration")))


def _named(row: dict, wanted: set[str]) -> str | None:
    lowered = {norm(k): v for k, v in row.items()}
    hit = next((lowered[k] for k in _CLIENT_KEYS if isinstance(lowered.get(k), str) and lowered[k] in wanted), None)
    return hit or next((v for v in row.values() if isinstance(v, str) and v in wanted), None)


def _walk(node, wanted: set[str], context: str, depth: int, inner: set[int]) -> dict[str, float] | None:
    if depth > 7:
        return None
    if isinstance(node, dict):
        present = {k for k in node if isinstance(k, str) and k in wanted}
        if present:
            found = {}
            for name in present:
                value = node[name]
                hours = _hours_in(value) if isinstance(value, dict) else hours_value(value, context)
                if hours is None:
                    break
                found[name] = hours
                if isinstance(value, dict):
                    inner.add(id(value))
            else:
                return found
        if len(wanted) == 1 and _named(node, wanted) and _hours_in(node) is not None:
            inner.add(id(node))
            return {_named(node, wanted): _hours_in(node)}
        for key, value in node.items():
            found = _walk(value, wanted, norm(key), depth + 1, inner)
            if found:
                return found
    elif isinstance(node, list) and node:
        rows = [(row, _named(row, wanted)) for row in node if isinstance(row, dict)]
        names = [name for _, name in rows if name]
        # A list naming a client twice holds the entries, not each client's hours.
        if names and len(names) == len(set(names)):
            found = {name: _hours_in(row) for row, name in rows if name and _hours_in(row) is not None}
            if found:
                inner.update(id(row) for row, name in rows if name)
                return found
        for value in node:
            found = _walk(value, wanted, context, depth + 1, inner)
            if found:
                return found
    return None


def clients_of(doc, wanted=CLIENTS) -> dict[str, float]:
    """Client -> hours for each of `wanted` the report names, wherever the JSON keeps them; {} when it names none."""
    return _walk(doc, set(wanted), "", 0, set()) or {}


def hours_of(doc, client: str) -> float:
    """The hours the report gives one client; 0 when it does not name the client."""
    return clients_of(doc, (client,)).get(client, 0.0)


def total_of(doc) -> float | None:
    """The total: the shallowest duration under a usual spelling, outside each client's own part of the report."""
    parts: set[int] = set()
    _walk(doc, set(CLIENTS), "", 0, parts)
    level = [doc]
    while level:
        following = []
        for node in level:
            if id(node) in parts:
                continue
            if isinstance(node, dict):
                hit = next((hours_value(v, norm(k)) for k, v in node.items()
                            if _a_total_key(norm(k)) and hours_value(v, norm(k)) is not None), None)
                if hit is not None:
                    return hit
                following.extend(v for k, v in node.items() if isinstance(v, (dict, list)) and k not in CLIENTS)
            elif isinstance(node, list):
                following.extend(v for v in node if isinstance(v, (dict, list)))
        level = following
    return None


def _durations_in(text: str) -> list[float]:
    found = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)]
    found += [int(h) + int(m) / 60 for h, m in re.findall(r"\b(\d+):(\d{2})\b", text)]
    found += [int(h) + int(m) / 60 for h, m in re.findall(r"\b(\d+)\s*h\w*\s*(\d+)\s*m", text, re.IGNORECASE)]
    return found


def shows(text: str, hours: float) -> bool:
    """Whether a readable report shows a duration: as a decimal rounded to one place or more, or as hours and minutes."""
    return any(abs(n - hours) < 0.051 for n in _durations_in(text))


def names_the_line(text: str, number: int) -> bool:
    """Whether a message names a line by its number: `line 3`, `Line #3:`, or `hours.txt:3`."""
    return bool(re.search(rf"(?i)\bline\b[^0-9\n]{{0,12}}\b{number}\b", text)
                or re.search(rf"\.txt:{number}\b", text))


def a_stack_trace(text: str) -> bool:
    return bool(re.search(r"^\s+at .+:\d+:\d+\)?\s*$", text, re.M)) or "node:internal" in text
