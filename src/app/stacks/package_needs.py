"""What each resolved package of a project says it needs, for the ecosystems whose lock does not mark what is for
development only (`app.analysis.development_only`): a package only a development package brings does not ship.

`needs_of(ecosystem, directory)` is {} wherever the answer would be a guess: no file says what ships, a workspace
whose members are not read here, or dependencies declared in a file not read here.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Callable

_A_NAME = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)")


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _toml(path: Path) -> dict:
    try:
        return tomllib.loads(_text(path))
    except tomllib.TOMLDecodeError:
        return {}


def _python_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip().lower())


def _installed_python(directory: Path) -> dict[str, set[str]]:
    """From the records of the project's own environment, by any extra a package may be asked for with."""
    manifest = _toml(directory / "pyproject.toml")
    if not ((directory / "requirements.txt").is_file() or manifest.get("project")
            or (manifest.get("tool") or {}).get("poetry")):
        return {}
    needs: dict[str, set[str]] = {}
    for record in directory.glob(".venv/lib/python*/site-packages/*.dist-info/METADATA"):
        name, required = "", set()
        for line in _text(record).splitlines():
            if not line.strip():
                break  # the headers end where the description begins
            header, _, value = line.partition(":")
            if header == "Name":
                name = _python_name(value)
            elif header == "Requires-Dist" and (found := _A_NAME.match(value)):
                required.add(_python_name(found.group(1)))
        if name:
            needs.setdefault(name, set()).update(required)
    return needs


def _cargo_lock(directory: Path) -> dict[str, set[str]]:
    if _toml(directory / "Cargo.toml").get("workspace"):
        return {}
    needs: dict[str, set[str]] = {}
    for package in _toml(directory / "Cargo.lock").get("package") or []:
        if isinstance(package, dict) and package.get("name"):
            needs.setdefault(str(package["name"]).lower(), set()).update(
                str(needed).split()[0].lower() for needed in package.get("dependencies") or [] if str(needed).strip())
    return needs


def _gemfile_lock(directory: Path) -> dict[str, set[str]]:
    if re.search(r"(?m)^\s*gemspec\b", _text(directory / "Gemfile")):
        return {}
    needs: dict[str, set[str]] = {}
    package = ""
    for line in _text(directory / "Gemfile.lock").splitlines():
        locked = re.match(r"^( {4}| {6})([\w.-]+)(?: \(|$)", line)
        if locked and len(locked.group(1)) == 4:
            package = locked.group(2).lower()
        elif locked and package:
            needs.setdefault(package, set()).add(locked.group(2).lower())
    return needs


_READERS: dict[str, Callable[[Path], dict[str, set[str]]]] = {
    "pypi": _installed_python, "crates": _cargo_lock, "rubygems": _gemfile_lock}


def needs_of(ecosystem: str, directory: str | Path) -> dict[str, set[str]]:
    """Each package resolved in `directory` -> the packages it says it needs; {} when that cannot be told."""
    reader = _READERS.get(ecosystem)
    return reader(Path(directory)) if reader else {}


__all__ = ["needs_of"]
