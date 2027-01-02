"""The pack's own type check, run once every work order is done: parts that do not fit together, with both files (M2.43).

Measured on a medium product with a typed page: one file handed a part a property the part does not take, the build
dropped the types unread, and nothing in the harness asked the compiler. The same three page tests failed at every
round; fixers rewrote one side four times and never saw the other.

A pack declares the command (`StackPack.typecheck`), which of its errors are certain (`type_errors`), and which files a
line's names come from (`other_side`). The errors go to three places: the builders, before the unit tests are written
(`built_before_testing`); the drafting repair (`builder_facts.compiler_lines`); and, where two of the product's files
disagree, a defect at the gate and at each test round that names both. The output is kept with the product's
fingerprint, so the check runs once per version of the product. Nothing here raises: a check that cannot run says
nothing.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Sequence

logger = logging.getLogger(__name__)

#: How a defect for two files that do not fit begins; what settles one looks for it.
DO_NOT_FIT = "Two files of the product do not fit together: "
#: Where the last output is kept (the harness's own folder: not part of the product, not in git).
RECORD = ".harness/type-check.json"
#: The exit code of a command the sandbox stopped at its time limit.
_TIMED_OUT = 124
#: How much output is kept, and the bounds of what is said of it.
MOST_OUTPUT = 60_000
MOST_MESSAGE = 260
MOST_DECLARED = 320
MOST_DEFECTS = 8
MOST_ERRORS_A_DEFECT = 6

Runner = Callable[[Sequence[str], str, str], dict[str, Any]]


@dataclass(frozen=True)
class Fault:
    """One certain error, its paths relative to the workspace; `name` comes from `other`, "" when from no other file."""

    file: str
    line: int
    code: int
    message: str
    name: str = ""
    other: str = ""


def _exit_code(outcome: dict[str, Any]) -> int | None:
    try:
        return int(str(outcome.get("returncode")).strip())
    except ValueError:
        return None


def _the_output(root: Path, pack: Any, project: str, runner: Runner | None) -> str | None:
    """What the check prints on the product as it is now; None when it gave no answer."""
    from app.acceptance.unstable import fingerprint

    said = " ".join(pack.typecheck)
    now = fingerprint(root)
    try:
        kept = json.loads((root / RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        kept = {}
    if now and isinstance(kept, dict) and kept.get("fingerprint") == now and kept.get("command") == said:
        return str(kept.get("output") or "")
    if runner is None:
        from app.stacks.scaffold import sandbox_runner

        runner = sandbox_runner(root)
    outcome = runner(list(pack.typecheck), "default", project) or {}
    if _exit_code(outcome) == _TIMED_OUT or not (outcome.get("stdout") or "returncode" in outcome):
        return None
    output = f"{outcome.get('stdout') or ''}\n{outcome.get('stderr') or ''}"[:MOST_OUTPUT]
    if _exit_code(outcome) != 0 and not pack.type_errors(output):
        return output  # a checker that could not start is no answer to keep: it may start once its packages are in
    try:
        (root / RECORD).parent.mkdir(parents=True, exist_ok=True)
        (root / RECORD).write_text(json.dumps({"fingerprint": now, "command": said, "output": output}), encoding="utf-8")
    except OSError:
        logger.debug("Could not keep the type check's output", exc_info=True)
    return output


def _still_to_be_written(root: Path) -> list[str]:
    """Files the plan gives a work order that are not there yet, each without its suffix: a name one will define is
    not missing."""
    from app.tools.repository import WORK_ORDER_FILES

    try:
        table = json.loads((root / WORK_ORDER_FILES).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [Path(name).stem for name in table if not (root / name).exists()] if isinstance(table, dict) else []


def faults(repo_root: str | Path, runner: Runner | None = None) -> list[Fault] | None:
    """The certain errors in the product's own code, tests left out; None when no check is declared or none answered."""
    try:
        from app.analysis.file_kinds import classify_file
        from app.stacks import contract

        root = Path(repo_root)
        found = contract.the_pack(root)
        if found is None or not found[0].typecheck or found[0].type_errors is None:
            return None
        pack, record = found
        project = str(record.get("project") or "")
        output = _the_output(root, pack, project, runner)
        if output is None:
            return None
        base = (root / project) if project else root
        prefix = f"{project}/" if project else ""
        waiting = _still_to_be_written(root)
        out: list[Fault] = []
        for file, line, code, message in pack.type_errors(output):
            file = _within(file, base)
            if not file or classify_file(f"{prefix}{file}") != "application":
                continue
            if any(re.search(rf"[/'\"]{re.escape(stem)}(?:\.\w+)?['\"]", message) for stem in waiting if stem):
                continue
            sides = [(n, f) for n, f in (pack.other_side(base, file, line) if pack.other_side else ()) if f != file]
            name, other = _the_side_named(sides, message, base)
            fault = Fault(f"{prefix}{file}", line, code, " ".join(message.split()), name, f"{prefix}{other}" if other else "")
            if fault not in out:
                out.append(fault)
        return out
    except Exception:  # noqa: BLE001 - a check that cannot run says nothing
        logger.debug("Could not run the pack's type check", exc_info=True)
        return None


def _within(file: str, base: Path) -> str:
    """A checker's path as one relative to the project; "" for a file outside it."""
    path = Path(file)
    if not path.is_absolute():
        return path.as_posix().removeprefix("./")
    for start in (base.resolve(), Path("/workspace") / base.name, Path("/workspace")):
        if path.is_relative_to(start):
            return path.relative_to(start).as_posix()
    return ""


def _the_side_named(sides: Sequence[tuple[str, str]], message: str, base: Path) -> tuple[str, str]:
    """Of the names a line takes from other files, the one the error is about: the one it names, or whose file declares
    a type it names, else the last on the line."""
    if not sides:
        return "", ""
    words = set(re.findall(r"[A-Za-z_$][\w$]*", message))
    for name, file in sides:
        if name in words:
            return name, file
    for name, file in sides:
        try:
            text = (base / file).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if any(_declaration(text, word) for word in words if word[:1].isupper()):
            return name, file
    return sides[-1]


def _declaration(text: str, name: str) -> re.Match[str] | None:
    return re.search(rf"(?m)^[^\n/*]*\b(?:interface|type|class|struct|function|const|let|def|fn|func)\s+{re.escape(name)}\b",
                     text)


def what_it_declares(repo_root: str | Path, fault: Fault) -> str:
    """The other file's declaration the error is about: the type the message names there, else the name itself."""
    try:
        text = (Path(repo_root) / fault.other).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    types = [word for word in dict.fromkeys(re.findall(r"[A-Za-z_$][\w$]*", fault.message)) if word[:1].isupper()]
    for name in [*types, fault.name]:
        match = _declaration(text, name)
        if match:
            shown = " ".join("\n".join(text[match.start():].splitlines()[:12]).split())
            return shown if len(shown) <= MOST_DECLARED else shown[:MOST_DECLARED].rstrip() + " ..."
    return ""


def _short(message: str) -> str:
    return message if len(message) <= MOST_MESSAGE else f"{message[:60].rstrip()} ... {message[-(MOST_MESSAGE - 65):]}"


def as_line(repo_root: str | Path, fault: Fault) -> str:
    """The error as a builder reads it: its place, what is wrong, and the other side with what it declares."""
    said = f"- In `{fault.file}` line {fault.line}: {_short(fault.message)}"
    if fault.other:
        declared = what_it_declares(repo_root, fault)
        said += f" (`{fault.name}` is defined in `{fault.other}`" + (f": `{declared}`)" if declared else ")")
    return said


def seams(repo_root: str | Path, runner: Runner | None = None) -> list[list[Fault]]:
    """The errors where two of the product's files disagree, those of one pair of files together."""
    pairs: dict[tuple[str, str], list[Fault]] = {}
    for fault in faults(repo_root, runner) or []:
        if fault.other:
            pairs.setdefault((fault.file, fault.other), []).append(fault)
    return list(pairs.values())[:MOST_DEFECTS]


def prove(repo_root: str | Path, pack: Any, project: str, runner: Runner | None = None) -> tuple[bool, str]:
    """For the pack check only (`scripts/loop/verify_packs.py`): the declared command runs on the pack's own scaffold
    and finds nothing in it. A command that cannot run would leave every run of the pack unchecked, in silence."""
    if not pack.typecheck:
        return True, ""
    from app.stacks.scaffold import sandbox_runner

    outcome = (runner or sandbox_runner(repo_root))(list(pack.typecheck), "default", project) or {}
    if _exit_code(outcome) == 0:
        return True, ""
    said = f"{outcome.get('stdout') or ''}\n{outcome.get('stderr') or ''}\n{outcome.get('error') or ''}".strip()
    return False, f"`{' '.join(pack.typecheck)}` exited {outcome.get('returncode')}: {said[:1500]}"


def description(pair: Sequence[Fault]) -> str:
    """What the defect for one pair says, in a form `still_raised` reads back."""
    return (f"{DO_NOT_FIT}`{pair[0].file}` and `{pair[0].other}`. The type check reports "
            + " | ".join(f"`{f.file}` line {f.line}: {_short(f.message)}" for f in pair[:MOST_ERRORS_A_DEFECT]))


def still_raised(repo_root: str | Path, said: str, runner: Runner | None = None) -> bool | None:
    """Whether the type check still reports what such a defect names; None for another defect, or with no answer."""
    said = " ".join(str(said or "").split())
    if not said.startswith(DO_NOT_FIT):
        return None
    now = faults(repo_root, runner)
    if now is None:
        return None
    # What is reported now is looked for in the defect, never the defect cut into its messages: a message may hold the
    # mark they are joined with (`string | undefined`), and its defect was closed with nothing changed (LF.2566).
    named = said.partition("reports ")[2]
    return any(re.search(rf"`{re.escape(fault.file)}` line \d+: {re.escape(_short(fault.message))}", named) for fault in now)


__all__ = ["DO_NOT_FIT", "Fault", "as_line", "description", "faults", "prove", "seams", "still_raised", "what_it_declares"]
