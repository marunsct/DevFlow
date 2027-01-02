"""The file of the product a start script runs (M2.24).

A proven setup says which file the product serves from, and every stage is told it. Measured twice: the team wrote the
service in files of its own, changed the start script to run them, and every stage and the delivered report still named
the setup's stub as what is served; the report advised removing the real application. What the start script runs is the
one thing that cannot be out of date.
"""
from __future__ import annotations

import re
from pathlib import Path

from app.stacks.languages import LANGUAGES

_CODE = tuple(dict.fromkeys(suffix for row in LANGUAGES for suffix in row.suffixes))
#: A word of a shell command: a path, a dotted module, or `module:name`.
_A_WORD = re.compile(r"[\w./-]+(?::[\w.]+)?")


def _the_file(project: Path, word: str) -> str:
    """The product's code file `word` names - a path, a dotted module, or `module:application` - or ""."""
    name = word.split(":", 1)[0].removeprefix("./")
    if not name or name.startswith(("/", "-", ".")):
        return ""
    module = name.replace(".", "/")
    candidates = [name] if name.endswith(_CODE) else [
        *(module + suffix for suffix in _CODE), *(f"{module}/__main__{suffix}" for suffix in _CODE)]
    return next((path for path in candidates if (project / path).is_file()), "")


def what_it_runs(project: str | Path, script: str = "start.sh") -> str:
    """The project-relative code file `script` starts, from its last command that names one; "" when none does."""
    base = Path(project)
    try:
        lines = (base / script).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    for line in reversed(lines):
        if line.lstrip().startswith("#"):
            continue
        for word in _A_WORD.findall(line):
            found = _the_file(base, word)
            if found:
                return found
    return ""


__all__ = ["what_it_runs"]
