"""Where a fault can be besides the code a failure names: data files, and the file that defines a named symbol.

Two measured failures of the step that picks the file to change (`localisation`). A service did not start because its
schema file had no separator between two statements. The step was given what each code file *defines*; the schema file
defines nothing, so it was not in the request at all, and the step named the file that reads it, twice. And a fault in
one line of a validation schema: the step named the schema's symbol and the route file that imports it, and the route
file was accepted because the name appears in it; two rewrites of route files changed nothing.

So: every product file that defines nothing is listed with the files that read it, the text of those a file the
failure names reads is shown (`listing`, `texts_read_by`), and a named symbol brings in the file that defines it,
ahead of files that only use it (`with_their_definers`). Nothing names a language: a file reads another when it holds
its name.
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Callable, Iterable, Mapping

#: The heading of the files a map of definitions leaves out.
LISTED = "Product files that define nothing by name (data, schemas, templates, settings), and what reads each:"
#: The heading of the texts of those the failing files read.
SHOWN = "What the files the failure names read, whole or from its start:"
#: At most this many listed, this many shown, and this much of each.
MOST_LISTED, MOST_SHOWN, MOST_CHARACTERS = 60, 4, 3_000
#: Files one symbol is defined in past which the name says nothing of where the fault is.
MOST_DEFINERS = 2


def _product(path: str) -> bool:
    from app.analysis.file_kinds import classify_file

    return not path.startswith(("docs/", ".")) and classify_file(path) in ("application", "config")


def without_definitions(files: Mapping[str, str]) -> list[str]:
    """The product's files of `files` a map of definitions does not hold, in path order."""
    from app.agents.project_memory import defines_something

    return [path for path in sorted(files) if _product(path) and files[path].strip() and not defines_something(files[path])]


def holds_no_symbol(path: str, text: str) -> bool:
    """Whether `path` is data: no program's source, and nothing in it is defined by name."""
    from app.agents.project_memory import defines_something
    from app.analysis.file_kinds import BEHAVIOUR_SUFFIXES

    return PurePosixPath(path).suffix.lower() not in BEHAVIOUR_SUFFIXES and not defines_something(text)


def readers_of(path: str, files: Mapping[str, str]) -> list[str]:
    """The product files whose text holds `path`'s file name, or its folder's pattern (`schema/*.sql`)."""
    name, suffix = PurePosixPath(path).name, PurePosixPath(path).suffix
    held = re.compile(rf"(?<![\w.-]){re.escape(name)}(?![\w-])" + (rf"|\*{re.escape(suffix)}(?!\w)" if suffix else ""))
    return [other for other in sorted(files) if other != path and _product(other) and held.search(files[other])]


def listing(files: Mapping[str, str]) -> str:
    """Every product file the map of definitions leaves out, one a line with what reads it; "" when none."""
    lines = []
    for path in (found := without_definitions(files))[:MOST_LISTED]:
        readers = readers_of(path, files)[:3]
        lines.append(f"- {path}" + (f" (read by {', '.join(readers)})" if readers else ""))
    if len(found) > MOST_LISTED:
        lines.append(f"(and {len(found) - MOST_LISTED} more)")
    return "\n".join([LISTED, *lines]) if lines else ""


def texts_read_by(named: Iterable[str], files: Mapping[str, str]) -> str:
    """The text of the files without definitions that a file of `named` reads, the last named first - a trace ends where
    the failure is raised; "" when none."""
    shown: list[str] = []
    order = list(reversed([path for path in dict.fromkeys(named) if path in files]))
    held = {path: readers_of(path, files) for path in without_definitions(files)}
    for reader in order:
        shown += [path for path, readers in held.items() if reader in readers and path not in shown]
    parts = []
    for path in shown[:MOST_SHOWN]:
        text = files[path]
        cut = f"\n(cut: {len(text) - MOST_CHARACTERS:,} more characters)" if len(text) > MOST_CHARACTERS else ""
        parts.append(f"`{path}`:\n{text[:MOST_CHARACTERS].rstrip()}{cut}")
    return "\n\n".join([SHOWN, *parts]) if parts else ""


def _symbol(name: str) -> str:
    """The name a symbol's answer ends in: `ItemStore.save()` is `save`, `def issue_token` is `issue_token`."""
    words = re.findall(r"[A-Za-z_$][\w$]*", str(name or "").split("(", 1)[0])
    return words[-1] if words else ""


def defines(text: str, symbol: str) -> bool:
    """Whether a line of `text` defines `symbol`, rather than importing or using it."""
    name = re.escape(symbol)
    definition = re.compile(
        r"^\s*(?:[a-z()]+\s+)*?(?:class|interface|type|enum|struct|trait|record|module|object|def|func|fn|fun|function\*?|"
        rf"const|let|var|val)\s+(?:\([^)\n]*\)\s*)?(?:self\.)?{name}(?![\w$])"
        rf"|^{name}\s*(?::[^=\n]+)?=(?![=>])|\bexports\.{name}\s*=(?!=)"
        rf"|^\s*(?:(?:public|private|protected|internal|static|final|abstract|override|virtual|async)\s+)+"
        rf"[\w<>\[\],.?]+(?:\s+[\w<>\[\],.?]+)*\s+{name}\s*\(")
    return any(definition.search(line) and not re.search(r"\brequire\s*\(|\bimport\s*\(|^\s*(?:import|from)\b", line)
               for line in text.splitlines())


def with_their_definers(chosen: list[str], symbols: Iterable[str], code: Mapping[str, str],
                        may_write: Callable[[str], bool]) -> list[str]:
    """`chosen` with the file that defines each named symbol none of them defines, and the files that define one ahead
    of those that only use one. `code`: the product's own code, path to text."""
    names = list(dict.fromkeys(name for name in map(_symbol, symbols) if len(name) > 2))
    defining = {name: [path for path, text in code.items() if defines(text, name)] for name in names}
    first = [path for path in chosen if any(path in found for found in defining.values())]
    brought: list[str] = []
    for found in defining.values():
        if found and len(found) <= MOST_DEFINERS and not any(path in chosen for path in found):
            brought += [path for path in found if path not in brought and may_write(path)]
    return [*first, *brought, *(path for path in chosen if path not in first)]


__all__ = ["LISTED", "SHOWN", "defines", "holds_no_symbol", "listing", "readers_of", "texts_read_by", "with_their_definers",
           "without_definitions"]
