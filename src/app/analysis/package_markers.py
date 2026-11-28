"""Whether a planned code file is a package marker with no code of its own, so it earns no unit test of its own.

Measured on stored runs (2026-11-29): of 208 workspaces with Python unit tests, six held a `tests/test___init__.py`
for an `__init__.py` that defined nothing (a docstring, `__version__`, or re-exports) and one a `test___main__.py`;
each came from the testing work order the harness writes when a plan has none, which gave every code file a test
named after it. On one tasks API run the file was drafted as a third copy of the route tests, failed all run on its
own fixture ("no such table: accounts"), and a fix guard read a renamed test's outcome off its same-named copy there.

What marks a package is the language's (`LanguageSupport.package_markers`). Such a file defines nothing of its own
when, written, its syntax tree holds no definition; not yet written, when the specification gives it no function
contract. One the specification gives functions, one that defines code, and a product whose only code files are
markers keep their tests: a test a plan asks for is never dropped here.
"""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

from app.stacks.languages import LANGUAGES, Gap

_PATH_TOKEN = re.compile(r"[\w./@+-]+")


def _markers_for(path: str) -> tuple[str, ...]:
    suffix = PurePosixPath(path).suffix.lower()
    row = next((row for row in LANGUAGES if suffix in row.suffixes), None)
    if row is None or isinstance(row.package_markers, Gap):
        return ()
    return row.package_markers


def is_package_marker(path: str) -> bool:
    """Whether the file's name is one its language uses to mark a package or run one by its name."""
    return PurePosixPath(str(path)).name in _markers_for(str(path))


def _field(specification: Any, name: str) -> list[str]:
    value = specification.get(name) if isinstance(specification, dict) else getattr(specification, name, None)
    return [str(entry) for entry in value or []]


def _named_by(path: str, text: str) -> bool:
    """Whether `text` names the file `path`, by its path from any folder or by its bare name."""
    plain = path.strip().lstrip("./")
    name = PurePosixPath(plain).name
    for token in _PATH_TOKEN.findall(text):
        token = token.strip("./`")
        if not token.endswith(name):
            continue
        if token == name or token == plain or plain.endswith("/" + token) or token.endswith("/" + plain):
            return True
    return False


def _defines_something(path: Path, relative: str) -> bool | None:
    """Whether the written file defines a function, class or other declaration; None when its language is not read."""
    from app.analysis import parsed_definitions

    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    parsed = parsed_definitions.read(relative, text)
    if parsed is None:
        return None
    return bool(parsed.definitions)


def defines_nothing_of_its_own(path: str, repo_root: str | Path | None, specification: Any = None) -> bool:
    """Whether `path` is a package marker that holds no code of its own: written and defining nothing, or not yet
    written and given no function contract by the specification. Never raises; False when unsure."""
    try:
        if not is_package_marker(path):
            return False
        if repo_root is not None:
            on_disk = Path(repo_root) / str(path).lstrip("./")
            if on_disk.is_file():
                defines = _defines_something(on_disk, str(path))
                return defines is False
        return not any(_named_by(str(path), contract) for contract in _field(specification, "function_contracts"))
    except Exception:  # noqa: BLE001 - unsure: the file keeps its test
        return False


def without_markers(paths: Iterable[str], repo_root: str | Path | None, specification: Any = None) -> tuple[list[str], list[str]]:
    """(the code files that earn a unit test of their own, the package markers left out). When every file is such a
    marker the product's code lives in them, and all are kept."""
    paths = list(paths)
    left_out = [p for p in paths if defines_nothing_of_its_own(p, repo_root, specification)]
    if len(left_out) == len(paths):
        return paths, []
    return [p for p in paths if p not in left_out], left_out
