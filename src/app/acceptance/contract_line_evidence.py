"""What else is known of a contract command line when its run alone does not decide it.

The release runs each command line of the specification's interface contract once. Three findings of one batch of
measured runs were reported against products that were right:

- a command the sandbox refused (`the_sandbox_refused`): a link into the machine's own program folder, read-only there,
  was called a broken contract, while the locked test of the same command, given a writable folder, passed;
- an example the specification worked out wrong (`the_suite_expects`): the locked suite expected, for the same input,
  exactly what the product printed, and passed;
- a line that starts the service (`starts_by_its_start_file`): the testing role may run no shell, so the line was "not
  checked" on a product every locked test had just been run against, started by that very file.

Pure but for reading the locked suite's files.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path, PurePosixPath
from typing import Any

#: A write refused by where the command ran: a read-only or full disk.
_READ_ONLY_OR_FULL = re.compile(
    r"[^\n]*(?:\bEROFS\b|\bread-only file ?system\b|\bENOSPC\b|\bno space left on device\b|\bEDQUOT\b|"
    r"\bdisk quota exceeded\b)[^\n]*", re.I)
#: Permission refused on the machine's own folders, which no product owns.
_THE_MACHINE_S_OWN = re.compile(
    r"[^\n]*(?:\bEACCES\b|\bpermission denied\b)[^\n]*?[\s'\"`(:]/(?:usr|opt|etc|lib\w*|s?bin|root|proc|sys)/[^\n]*", re.I)


def the_sandbox_refused(outcome: Any) -> str:
    """The line of a failed command's output that says the place it ran in refused it; "" when none does."""
    if not isinstance(outcome, dict):
        return ""
    said = "\n".join(str(outcome.get(key) or "") for key in ("error", "stderr", "stdout"))
    found = _READ_ONLY_OR_FULL.search(said) or _THE_MACHINE_S_OWN.search(said)
    return " ".join(found.group(0).split())[:160] if found else ""


#: Printed text shorter than this is in some literal by chance.
LEAST_PRINTED = 12
_QUOTED = re.compile(r"'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\"|`((?:[^`\\]|\\.)*)`")
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r"}


def _plain(text: str) -> str:
    return " ".join(str(text or "").split())


def _literals(path: Path) -> list[str]:
    """The string literals of a test file, their escapes read."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix == ".py":
        try:
            return [node.value for node in ast.walk(ast.parse(text))
                    if isinstance(node, ast.Constant) and isinstance(node.value, str)]
        except (SyntaxError, ValueError, RecursionError):
            return []
    return [re.sub(r"\\(.)", lambda m: _ESCAPES.get(m.group(1), m.group(1)), next((g for g in found.groups() if g), ""))
            for found in _QUOTED.finditer(text)]


def the_suite_expects(printed: str, line_s_text: str, folder: Path | None) -> str:
    """The locked test file that holds, as one literal, exactly what a command printed and none of which holds the
    contract line's own text; "" when there is none. For a suite that passes: its text is then the one that holds."""
    out, other = _plain(printed), _plain(line_s_text)
    if folder is None or len(out) < LEAST_PRINTED or not other:
        return ""
    from app.tools.repository import IGNORED_DIRECTORIES

    named = ""
    try:
        for path in sorted(p for p in Path(folder).rglob("*") if p.is_file() and p.stat().st_size < 1_000_000):
            if IGNORED_DIRECTORIES & set(path.relative_to(folder).parts):
                continue
            literals = [_plain(text) for text in _literals(path)]
            if any(other in text for text in literals):
                return ""
            if not named and out in literals:
                named = path.name
    except OSError:
        return ""
    return named


_AN_ASSIGNMENT = re.compile(r"^[A-Za-z_]\w*=")
_SHELLS = frozenset({"sh", "bash", "dash", "ash", "zsh"})
_WITHOUT_A_SETTING = re.compile(r"\b(?:unset|without|missing|no)\b|\benv\s+-[iu]\b", re.I)


def starts_by_its_start_file(command: str) -> bool:
    """Whether a command line only starts the product by its `start.sh`, every setting given."""
    words = [word for word in str(command or "").strip("` ").split() if not _AN_ASSIGNMENT.match(word)]
    if words and words[0] in _SHELLS:
        words = words[1:]
    return bool(words) and PurePosixPath(words[0]).name == "start.sh" and not _WITHOUT_A_SETTING.search(command)


__all__ = ["LEAST_PRINTED", "starts_by_its_start_file", "the_sandbox_refused", "the_suite_expects"]
