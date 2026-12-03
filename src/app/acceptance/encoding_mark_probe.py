"""A text file that begins with a byte order mark is read as the same text without it (LF.2002).

Measured in one release-candidate batch: a command-line tool reading a spreadsheet's export kept the file's byte order
mark (U+FEFF, which many spreadsheets and editors write at the start of a text file to mark its encoding) as part of
its first column's name, and was delivered with that loss unnamed. No check ran its command lines at all: each named
its file as a placeholder of a kind (`<data_file.csv>`), which only a bare `<file>` was ever given a sample for.

For each command line of the locked contract that reads one text file named by a placeholder - a bare `<file>`, or one
of a text format such files come in (`FORMATS`) - the command is run twice on the same sample: as written, then with
the mark before it. Only what the brief cannot have meant is claimed, and nothing about what the product prints for
the sample:

- the mark is printed as text where the file without it printed none (as itself past the output's first character, as
  `\\ufeff` the way JSON and many languages escape it, or as `ï»¿`, its bytes read one by one) - a product that copies
  its input out may start its output with the mark, which is not claimed; or
- the file without the mark is read as the line says (its exit code) and the file with it is not.

Asked at a green round, where a finding is a defect a fixer is given, and again at release (`probes_at_release`),
where it blocks. Two runs of a few command lines: always on, as every bug fix is.
"""
from __future__ import annotations

import logging
import re
import shlex
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

#: How the defect's description begins; the round raises it once, `still_raised` settles it, the release names it.
ENCODING_MARK_READ = "A text file that begins with a byte order mark is not read as the same text without it:"

MARK = "﻿"
MARK_BYTES = MARK.encode("utf-8")

#: The text formats whose files commonly begin with the mark, each with the sample the command is run on; "" is a
#: file of no format named (`<file>`, `<input_file>`).
FORMATS = {
    ".csv": "label,count\nalpha,1\nbeta,2\n",
    ".tsv": "label\tcount\nalpha\t1\nbeta\t2\n",
    ".txt": "the quick brown fox\njumps over the lazy dog\n",
    "": "the quick brown fox\njumps over the lazy dog\n",
}

#: The sample's name in the product's folder, with the format's suffix; written and removed by the probe.
SAMPLE_STEM = ".encoding-mark-sample"

#: Command lines run at most, each twice.
MOST_LINES = 3

#: A placeholder naming a file of one of `FORMATS`: `<data_file.csv>`, `<export.tsv>`.
_A_FILE_OF_A_FORMAT = re.compile(r"^<[^<>\s]*?(?P<suffix>\.(?:csv|tsv|txt))>$", re.I)

#: The mark shown as text: itself, escaped as JSON and many languages escape it, or its three bytes read one by one.
_THE_MARK_SHOWN = re.compile(r"﻿|\\u[fF][eE][fF][fF]|ï»¿|\\xef\\xbb\\xbf", re.I)


def _the_file_s_format(word: str) -> str | None:
    """The suffix of the text format a placeholder names a file of ("" for a bare `<file>`); None when it names none."""
    from app.acceptance import interface_contract as ic

    if ic._A_MISSING_PLACEHOLDER.match(word):  # noqa: SLF001 - one reading of a placeholder
        return None
    if ic._A_FILE_PLACEHOLDER.match(word):  # noqa: SLF001
        return ""
    found = _A_FILE_OF_A_FORMAT.match(word)
    return found.group("suffix").lower() if found else None


def commands_reading_a_text_file(checks: list[Any]) -> list[tuple[Any, str, str]]:
    """(the check, the command run on the sample, the sample's suffix) for each command line that reads one text file
    named by a placeholder, its other placeholders given the values the contract's own check gives; at most
    `MOST_LINES`, one per command."""
    from app.acceptance import interface_contract as ic

    out: list[tuple[Any, str, str]] = []
    seen: set[str] = set()
    for check in checks:
        if getattr(check, "kind", "") != "command" or len(out) >= MOST_LINES:
            continue
        try:
            words = shlex.split(check.command)
        except ValueError:
            continue
        formats = [(i, suffix) for i, word in enumerate(words) if (suffix := _the_file_s_format(word)) is not None]
        if len(formats) != 1:
            continue
        at, suffix = formats[0]
        words[at] = SAMPLE_STEM + suffix
        filled, _, _ = ic._with_sample_values(shlex.join(words))  # noqa: SLF001 - a number, a missing file
        if filled is None or filled in seen:
            continue
        seen.add(filled)
        out.append((check, filled, suffix))
    return out


def the_mark_shown(plain: str, marked: str) -> str | None:
    """The line where the output of the file with the mark shows the mark as text, the mark written as `\\ufeff`;
    None when it shows none the file without it did not. One mark as the output's very first character is a copy of
    the input, not claimed."""
    if _THE_MARK_SHOWN.search(plain or ""):
        return None
    body = marked[1:] if (marked or "").startswith(MARK) else (marked or "")
    found = _THE_MARK_SHOWN.search(body)
    if found is None:
        return None
    start, end = body.rfind("\n", 0, found.start()) + 1, body.find("\n", found.end())
    line = body[start:end if end >= 0 else len(body)].strip()
    return line.replace(MARK, "\\ufeff")[:160]


def _code(outcome: dict[str, Any]) -> int | None:
    try:
        return int(str(outcome.get("returncode")))
    except (TypeError, ValueError):
        return None


def _printed(outcome: dict[str, Any]) -> str:
    return str(outcome.get("stdout") or outcome.get("output") or "")


def encoding_mark_errors(repo_root: str | Path, *, runner: Any = None) -> list[dict[str, Any]] | None:
    """Each command line that reads a text file which begins with the mark otherwise than the same file without it:
    {"line", "criterion", "command", "kind": "shown" | "not_read", "shown" | "plain_code" and "marked_code"}.

    None when no command line reads such a file or the commands cannot run. Never raises."""
    try:
        from app.acceptance import interface_contract as ic
        from app.acceptance import suite
        from app.stacks import contract

        root = Path(repo_root)
        asked = commands_reading_a_text_file(ic.the_locked_contract(root))
        if not asked:
            return None
        found = contract.the_pack(root)
        project = str(((found[1] if found else None) or contract.read(root) or {}).get("project") or "")
        run = runner or suite._sandbox_runner(root)  # noqa: SLF001 - the suite's own runner
        run_as, names = ic._the_product_s_program(root)  # noqa: SLF001
        before = ic._what_git_sees_changed(root)  # noqa: SLF001
        errors: list[dict[str, Any]] = []
        ran = False
        try:
            for check, command, suffix in asked:
                sample = root / project / (SAMPLE_STEM + suffix)
                argv = shlex.split(command)
                if run_as and argv and argv[0] in names:
                    argv = [*run_as, *argv[1:]]
                text = FORMATS[suffix].encode("utf-8")
                sample.write_bytes(text)
                plain = run(argv, "test", project) or {}
                sample.write_bytes(MARK_BYTES + text)
                marked = run(argv, "test", project) or {}
                plain_code, marked_code = _code(plain), _code(marked)
                if plain_code is None or marked_code is None:
                    continue
                ran = True
                said = {"line": check.line, "criterion": check.criterion, "command": check.command}
                if plain_code == marked_code and (shown := the_mark_shown(_printed(plain), _printed(marked))):
                    errors.append({**said, "kind": "shown", "shown": shown})
                elif plain_code == check.exit_code and marked_code != plain_code:
                    errors.append({**said, "kind": "not_read", "plain_code": plain_code, "marked_code": marked_code})
        finally:
            for suffix in {suffix for _, _, suffix in asked}:
                (root / project / (SAMPLE_STEM + suffix)).unlink(missing_ok=True)
            ic._put_back_what_the_commands_wrote(root, before)  # noqa: SLF001
        return errors if ran else None
    except Exception:  # noqa: BLE001 - a check that cannot run says nothing
        logger.debug("Could not run the contract's commands on a file that begins with a byte order mark", exc_info=True)
        return None


def _each(error: dict[str, Any]) -> str:
    command = f"`{error['command']}`"
    if error["kind"] == "shown":
        return (f"{command} run on a file that begins with the mark printed it as text (`{error['shown']}`), where the "
                "same file without the mark printed none")
    return (f"{command} exited {error['marked_code']} on a file that begins with the mark, where the same file without "
            f"it exited {error['plain_code']}")


def encoding_mark_description(errors: list[dict[str, Any]]) -> str:
    """The defect's description: each command and what it did with the mark, then what a product does with one."""
    return (
        f"{ENCODING_MARK_READ} " + "; ".join(_each(error) for error in errors[:MOST_LINES]) + ". A byte order mark "
        "(U+FEFF) at the start of a text file is how many spreadsheets and editors record the file's encoding; it is "
        "not part of the text. The product drops it when it reads the file, so the first value it reads - a first "
        "column's name, a first word - is the same as in the file without it, and such a file is read like any other."
    )


def a_defect(errors: list[dict[str, Any]], owner: str) -> Any:
    """The defect a green round raises for what the probe found."""
    from app.agents.specialists import ReportedDefect
    from app.sprint import cause

    return ReportedDefect(
        description=encoding_mark_description(errors),
        severity="major",
        reproduction_steps="; ".join(
            f"run `{error['command']}` on a text file, then on the same file with the bytes EF BB BF before its text"
            for error in errors[:MOST_LINES]),
        expected_behavior=("both files are read as the same text: the mark is not part of what the product reads or "
                           "prints"),
        actual_behavior="; ".join(_each(error) for error in errors[:MOST_LINES]),
        affected_files=[],
        owner=owner,
        kind=cause.PROBE_FINDING,
        evidence=[cause.a_probe_request("byte order mark", error["command"]) for error in errors][:cause.MOST_EVIDENCE],
    )


def still_raised(repo_root: str | Path, description: str, *, runner: Any = None) -> bool | None:
    """Whether a defect with this description would be raised again now; None when it is not this probe's or it
    cannot run."""
    text = str(description or "")
    if not text.startswith(ENCODING_MARK_READ):
        return None
    errors = encoding_mark_errors(repo_root, runner=runner)
    if errors is None:
        return None
    return any(f"`{error['command']}`" in text for error in errors)


__all__ = ["ENCODING_MARK_READ", "FORMATS", "MARK", "MOST_LINES", "a_defect", "commands_reading_a_text_file",
           "encoding_mark_description", "encoding_mark_errors", "still_raised", "the_mark_shown"]
