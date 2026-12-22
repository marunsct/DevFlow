"""Runs the program the way its brief says (`dupes <folder>`, `--min-size`, `--json`) and reads its report.

The brief asks for a Python command a person installs and then types as `dupes`, so the program is found the way an
install would find it, the product's own declaration first: the `dupes` entry (else the only one) of `pyproject.toml`'s
`[project.scripts]` or `[tool.poetry.scripts]`, of `setup.cfg`'s console scripts or of `setup.py`; else an executable
`dupes` script; else the module `dupes` run with `python -m`; else a usual entry file (`dupes.py`, `main.py`,
`cli.py`, `__main__.py`, ...) or the only package with a `__main__.py`. It runs as its own process with the product's
own interpreter when it ships one, else with packages it declares installed first, as a person checking it out would.
When none is there, every test fails with "rig could not find the program ...".

The brief names the options and nothing about the JSON's shape or the readable report's layout. So the JSON's groups
are found wherever they are: a list of lists of paths, a list of objects each holding its files (as paths or as
objects naming a path), or an object keyed by a hash or a size whose values are the groups; a path counts when it is a
file of the folder, written relative to the folder, relative to where the program ran, or in full. The space to get
back is the shallowest number under a key saying wasted, reclaimable, recoverable, saved, free or space, outside the
groups (bytes, unless its key or text names another unit; a unit such as `kB` read with 1000 or 1024 to it), or such a
number inside an object under that key (`{"bytes": n, "human": "2.7 kB"}`). The readable report is held only to what a
reader looks for: each copy's path, and the space to get back in bytes or in a usual unit, rounded as people round.
"""

from __future__ import annotations

import configparser
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import pytest

try:
    import tomllib
except ModuleNotFoundError:  # Python before 3.11
    tomllib = None

PRODUCT = Path(os.environ["PRODUCT_DIR"])
PROGRAM = "dupes"
FOLDER = "photos"

_ENTRY_FILES = tuple(f"{folder}{name}.py" for folder in ("", "src/", "bin/", "scripts/")
                     for name in (PROGRAM, "main", "cli", "__main__", "app", "run"))
_SCRIPT_FILES = (PROGRAM, f"bin/{PROGRAM}", f"scripts/{PROGRAM}")
_FILE_KEYS = ("path", "file", "filepath", "fullpath", "relativepath", "relpath", "filename", "name", "location")
_GROUP_KEYS = ("files", "paths", "copies", "duplicates", "members", "items", "group", "entries", "list", "matches",
               "identical", "filelist")
_SPACE_WORDS = ("wast", "reclaim", "recover", "sav", "getback", "space", "free", "redundant", "duplicatebytes",
                "duplicatesize", "extra", "excess")
_UNITS = {"": 0, "b": 0, "byte": 0, "bytes": 0, "k": 1, "kb": 1, "kib": 1, "m": 2, "mb": 2, "mib": 2, "g": 3, "gb": 3,
          "gib": 3}
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def rig_could_not_find(what: str):
    pytest.fail(f"rig could not find {what}")


def norm(key) -> str:
    return re.sub(r"[^a-z0-9]", "", str(key).lower())


# Finding the program.

def _search_path() -> str:
    return os.pathsep.join(str(p) for p in (PRODUCT, PRODUCT / "src") if p.is_dir())


def _toml(path: Path) -> dict:
    if tomllib is None or not path.is_file():
        return {}
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def declared_entry_points() -> dict[str, str]:
    """Every console script the product declares: name -> `module:function`."""
    found: dict[str, str] = {}
    project = _toml(PRODUCT / "pyproject.toml")
    for table in ((project.get("project") or {}).get("scripts"),
                  ((project.get("tool") or {}).get("poetry") or {}).get("scripts")):
        if isinstance(table, dict):
            found.update({k: v for k, v in table.items() if isinstance(v, str) and ":" in v})
    if (PRODUCT / "setup.cfg").is_file():
        parser = configparser.ConfigParser()
        try:
            parser.read(PRODUCT / "setup.cfg", encoding="utf-8")
            text = parser.get("options.entry_points", "console_scripts", fallback="")
        except configparser.Error:
            text = ""
        for line in text.splitlines():
            if "=" in line and ":" in line:
                name, target = (part.strip() for part in line.split("=", 1))
                found.setdefault(name, target)
    if (PRODUCT / "setup.py").is_file():
        text = (PRODUCT / "setup.py").read_text(encoding="utf-8", errors="replace")
        for name, target in re.findall(r"""['"]\s*([\w.-]+)\s*=\s*([\w.]+\s*:\s*[\w.]+)\s*['"]""", text):
            found.setdefault(name, target.replace(" ", ""))
    return found


def _declared_packages() -> list[str]:
    project = _toml(PRODUCT / "pyproject.toml")
    wanted = [d for d in ((project.get("project") or {}).get("dependencies") or []) if isinstance(d, str)]
    poetry = ((project.get("tool") or {}).get("poetry") or {}).get("dependencies") or {}
    wanted += [name for name in poetry if name.lower() != "python"]
    if (PRODUCT / "requirements.txt").is_file():
        wanted += [line.strip() for line in (PRODUCT / "requirements.txt").read_text().splitlines()
                   if line.strip() and not line.strip().startswith(("#", "-"))]
    return wanted


@lru_cache(maxsize=1)
def python() -> str:
    """The product's own interpreter when it ships one that runs; else this one, with the packages the product declares
    installed beside it when they are not importable here."""
    own = PRODUCT / ".venv" / "bin" / "python"
    if own.exists() and subprocess.run([str(own), "-c", "pass"], capture_output=True).returncode == 0:
        return str(own)
    wanted = _declared_packages()
    if not wanted:
        return sys.executable
    home = Path(tempfile.gettempdir()) / f"dupes-rig-{hashlib.sha1(str(PRODUCT).encode()).hexdigest()[:10]}"
    interpreter = home / "bin" / "python"
    if not interpreter.exists():
        subprocess.run([sys.executable, "-m", "venv", "--system-site-packages", str(home)], capture_output=True)
        subprocess.run([str(interpreter), "-m", "pip", "install", "--quiet", *wanted], capture_output=True,
                       timeout=900)
    return str(interpreter) if interpreter.exists() else sys.executable


def _runs_python(script: Path) -> bool:
    try:
        first = script.read_text(encoding="utf-8", errors="replace").splitlines()[:1]
    except OSError:
        return False
    return bool(first) and first[0].startswith("#!") and "python" in first[0]


def _a_module(name: str) -> bool:
    return any((base / name / "__main__.py").is_file() or (base / f"{name}.py").is_file()
               for base in (PRODUCT, PRODUCT / "src"))


@lru_cache(maxsize=1)
def command() -> tuple[str, ...]:
    """What runs the program, the arguments following it."""
    declared = declared_entry_points()
    target = declared.get(PROGRAM) or (next(iter(declared.values())) if len(declared) == 1 else None)
    if target:
        module, _, function = target.partition(":")
        call = ("import functools, importlib, sys; sys.argv[0] = %r; "
                "sys.exit(functools.reduce(getattr, %r.split('.'), importlib.import_module(%r))())"
                % (PROGRAM, function.strip(), module.strip()))
        return python(), "-c", call
    for name in _SCRIPT_FILES:
        script = PRODUCT / name
        if script.is_file():
            if _runs_python(script) or script.suffix == ".py":
                return python(), str(script)
            if os.access(script, os.X_OK):
                return (str(script),)
    if _a_module(PROGRAM):
        return python(), "-m", PROGRAM
    for name in _ENTRY_FILES:
        if (PRODUCT / name).is_file():
            return python(), str(PRODUCT / name)
    packages = sorted({p.parent.name for base in (PRODUCT, PRODUCT / "src") for p in base.glob("*/__main__.py")
                       if p.parent.name not in ("tests", "test")})
    if len(packages) == 1:
        return python(), "-m", packages[0]
    rig_could_not_find(f"the program: no console script in pyproject.toml, setup.cfg or setup.py, no script named "
                       f"{_SCRIPT_FILES}, no module {PROGRAM!r}, none of {_ENTRY_FILES} and no single package with a "
                       f"__main__.py in {PRODUCT}")


def run(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    path = os.pathsep.join(p for p in (_search_path(), os.environ.get("PYTHONPATH", "")) if p)
    done = subprocess.run([*command(), *args], cwd=cwd, capture_output=True, text=True, timeout=180,
                          env={**os.environ, "PYTHONPATH": path, "NO_COLOR": "1", "PYTHONIOENCODING": "utf-8"})
    done.stdout, done.stderr = _ANSI.sub("", done.stdout), _ANSI.sub("", done.stderr)
    return done


# Making folders to look through.

def make(tmp_path: Path, files: dict[str, bytes | str]) -> Path:
    """The folder `photos` under tmp_path with these files (relative path -> content)."""
    folder = tmp_path / FOLDER
    folder.mkdir(exist_ok=True)
    for name, content in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode() if isinstance(content, str) else content)
    return folder


def blob(seed: str, size: int) -> bytes:
    """`size` bytes of content of its own, the same for the same seed."""
    return b"".join(hashlib.sha256(f"{seed}/{n}".encode()).digest() for n in range(size // 32 + 1))[:size]


def report_json(tmp_path: Path, *options: str):
    done = run(FOLDER, *options, "--json", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    try:
        return json.loads(done.stdout)
    except ValueError:
        pytest.fail(f"--json printed no JSON: {done.stdout[:500]}")


# Reading the JSON.

def _relative(text, tmp_path: Path) -> str | None:
    """A path the product printed, as a path relative to the folder; None when it names no file of the folder."""
    if not isinstance(text, str) or not text.strip():
        return None
    folder = (tmp_path / FOLDER).resolve()
    for candidate in (Path(text), tmp_path / text, folder / text):
        try:
            resolved = candidate.resolve()
        except (OSError, ValueError):
            continue
        if resolved.is_file() and folder in resolved.parents:
            return resolved.relative_to(folder).as_posix()
    return None


def _files_in(entry, tmp_path: Path) -> list[str] | None:
    """A group's files as relative paths, from a list of paths or of objects naming one, or an object holding such a
    list; None when the entry is not a group."""
    if isinstance(entry, list) and entry:
        found = []
        for item in entry:
            if isinstance(item, dict):
                lowered = {norm(k): v for k, v in item.items()}
                item = next((lowered[k] for k in _FILE_KEYS if _relative(lowered.get(k), tmp_path)), None)
            path = _relative(item, tmp_path)
            if path is None:
                return None
            found.append(path)
        return found
    if isinstance(entry, dict):
        lowered = {norm(k): v for k, v in entry.items()}
        for key in (*_GROUP_KEYS, *lowered):
            inner = _files_in(lowered.get(key), tmp_path)
            if inner:
                return inner
    return None


def groups_of(doc, tmp_path: Path, depth: int = 0) -> list[list[str]] | None:
    """The groups of copies in the product's order, each as relative paths; [] when the report holds an empty list of
    groups, None when it holds no groups at all.

    A list whose every entry is a group, or an object (keyed by a hash or a size) whose every value is one, is the
    groups; else the first such part inside the report."""
    if depth > 6:
        return None
    if isinstance(doc, (list, dict)) and not doc:
        return [] if depth == 0 else None
    entries = doc if isinstance(doc, list) else list(doc.values()) if isinstance(doc, dict) else []
    if entries and all(isinstance(e, (list, dict)) for e in entries):
        found = [_files_in(entry, tmp_path) for entry in entries]
        if all(g and len(g) >= 2 for g in found):
            return found
    if isinstance(doc, dict):
        lowered = {norm(k): v for k, v in doc.items()}
        for key in ("groups", "duplicates", "duplicategroups", "duplicatesets", "sets", "copies", "results", "dupes",
                    "matches"):
            if isinstance(lowered.get(key), (list, dict)) and not lowered[key]:
                return []
    for value in entries:
        if isinstance(value, (dict, list)):
            inner = groups_of(value, tmp_path, depth + 1)
            if inner is not None:
                return inner
    return None


def groups(doc, tmp_path: Path) -> list[list[str]]:
    found = groups_of(doc, tmp_path)
    if found is None:
        rig_could_not_find(f"the groups of copies in the JSON: no list of groups of paths of the folder in {doc!r:.600}")
    return found


def sets(found: list[list[str]]) -> list[frozenset]:
    return [frozenset(g) for g in found]


class Size(float):
    """Bytes read from a size given in a larger unit; `readings` holds every value the unit may mean (a `kB` is 1000
    bytes or 1024, as programs differ; a `KiB` is 1024)."""

    readings: tuple[float, ...] = ()


def _sized(number: float, unit: str) -> float:
    power = _UNITS[unit]
    if not power:
        return float(number)
    size = Size(number * 1024 ** power)
    size.readings = (number * 1024 ** power,) if "i" in unit else (number * 1024 ** power, number * 1000 ** power)
    return size


def _size_in(value, key: str = "") -> float | None:
    """Bytes from a number (in the unit its key names, else bytes) or a text such as `1.5 KB`; from an object, its
    number of bytes (`{"bytes": 2700, "human": "2.6 KiB"}`) or else its sized text."""
    if isinstance(value, bool):
        return None
    unit = next((u for u in ("kib", "mib", "gib", "kb", "mb", "gb") if key.endswith(u)), "")
    if isinstance(value, (int, float)):
        return _sized(float(value), unit)
    if isinstance(value, str):
        match = re.fullmatch(r"\s*([\d.,]+)\s*([a-zA-Z]*)\s*", value)
        if match and match.group(2).lower() in _UNITS:
            return _sized(float(match.group(1).replace(",", "")), match.group(2).lower())
    if isinstance(value, dict):
        lowered = {norm(k): v for k, v in value.items()}
        for name in ("bytes", "sizebytes", "size", "value", "total", "amount", "raw"):
            if isinstance(lowered.get(name), (int, float)) and not isinstance(lowered[name], bool):
                return float(lowered[name])
        return next((_size_in(v) for v in lowered.values() if isinstance(v, str) and _size_in(v) is not None), None)
    return None


def space_of(doc) -> float | None:
    """The space to get back: the shallowest number (or sized text) under a key saying so, outside the groups."""
    level = [doc]
    while level:
        following = []
        for node in level:
            if not isinstance(node, dict):
                continue
            for key, value in node.items():
                k = norm(key)
                counts = any(w in k for w in ("count", "number")) or (
                    any(w in k for w in ("files", "groups", "copies")) and not any(u in k for u in ("byte", "size")))
                if any(w in k for w in _SPACE_WORDS) and not counts:
                    size = _size_in(value, k)
                    if size is not None:
                        return size
            following += [v for v in node.values() if isinstance(v, dict)]
        level = following
    return None


def space(doc) -> float:
    found = space_of(doc)
    if found is None:
        rig_could_not_find(f"the space to get back in the JSON: no number under a key saying wasted, reclaimable, "
                           f"recoverable, saved or space in {doc!r:.600}")
    return found


def same_size(found: float, wanted: int) -> bool:
    """A size given in bytes, or in a larger unit (of 1000 or 1024, as its text says) rounded the way people round (to a
    tenth or a hundredth)."""
    return any(abs(reading - wanted) <= max(0.5, wanted * 0.0006)
               or (wanted >= 1000 and abs(reading - wanted) <= 0.05 * 1024)
               for reading in (getattr(found, "readings", ()) or (found,)))


# Reading the readable report.

def shows_size(text: str, size: int) -> bool:
    """Whether a readable report shows a number of bytes: in full (with or without separators), or in a usual unit of
    1000 or 1024, rounded to what it shows."""
    plain = re.sub(r"(?<=\d)[,  _'](?=\d{3}\b)", "", text)
    if re.search(rf"(?<![\d.]){size}(?![\d]|\.\d)", plain):
        return True
    for number, unit in re.findall(r"(\d+(?:[.,]\d+)?)\s*([KkMmGg]i?[Bb]?|[Bb]ytes?|B)\b", text):
        power = _UNITS.get(unit.lower().rstrip("s"), _UNITS.get(unit.lower()))
        if power is None:
            continue
        digits = number.replace(",", ".")
        decimals = len(digits.split(".")[1]) if "." in digits else 0
        for base in (1000, 1024):
            if abs(float(digits) - size / base ** power) <= 0.5 * 10 ** -decimals + 1e-9:
                return True
    return False


def a_stack_trace(text: str) -> bool:
    return "Traceback (most recent call last)" in text


def snapshot(folder: Path) -> dict[str, tuple[bytes, int]]:
    return {p.relative_to(folder).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in sorted(folder.rglob("*")) if p.is_file()}
