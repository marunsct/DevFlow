"""A text file that begins with a byte order mark is read as the same text without it (LF.2002, LF.2084-2085).

Measured in one release-candidate batch: a command-line tool reading a spreadsheet's export kept the file's byte order
mark (U+FEFF, which many spreadsheets and editors write at the start of a text file to mark its encoding) as part of
its first column's name, and was delivered with that loss unnamed. No check ran its command lines at all: each named
its file as a placeholder of a kind (`<data_file.csv>`), which only a bare `<file>` was ever given a sample for.
Measured again on a later candidate (LF.2084): the specification wrote every contract line in prose
(`AC-1 CLI: python -m <package> <file_path> [--json]`), the locked contract held no command line, and the probe -
reading only those - had nothing to run and said nothing, while the brief itself named the command.

The commands asked, at most `MOST_LINES`, each reading one text file: the locked contract's command lines first; then
commands the specification, the criteria or the brief write any other way - in backquotes, after `command`, after a
label (`CLI: ...`) - that name the product's program; then, for a product that reads text files and runs as a
program, that program given one file. The file is a placeholder naming a file (`<file>`, `<file_path>`,
`<csv_file>`, `<data_file.csv>`) or a text file's own name (`valid.csv`); optional parts (`[--json]`) are left out, and
a command reading standard input is not asked. Each is run twice on the same sample: as written, then with the mark
before it. Only what the brief cannot have meant is claimed, and nothing about what the product prints for the sample:

- the mark is printed as text where the file without it printed none (as itself past the output's first character, as
  `\\ufeff` the way JSON and many languages escape it, or as `ï»¿`, its bytes read one by one) - a product that copies
  its input out may start its output with the mark, which is not claimed; or
- the file without the mark is read (exit 0) and the file with it is refused. A line holding a refusal is no claim, and
  neither kind is claimed for a product whose brief is about bytes themselves (ASCII, binary), which rightly keeps or
  refuses them.

Asked at a green round, where a finding is a defect a fixer is given, and again at release (`probes_at_release`),
where it blocks. A product that reads text files and could not be asked - no command found, none read the sample
without the mark (not found, every file refused), or the check failed - is named in the release's notes
(`encoding_mark_report`), never passed in silence. Two runs of a few commands: always on, as every bug fix is.
"""
from __future__ import annotations

import logging
import re
import shlex
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

#: How the defect's description begins; the round raises it once, `still_raised` settles it, the release names it.
ENCODING_MARK_READ = "A text file that begins with a byte order mark is not read as the same text without it:"
#: How the release's note begins when a product that reads text files could not be asked (LF.2085).
ENCODING_MARK_UNASKED = "Not checked whether the product reads a text file that begins with a byte order mark:"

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
#: Any placeholder, its words inside.
_A_PLACEHOLDER = re.compile(r"^<([^<>]{1,60})>$")
#: The words of a placeholder that name a file to read, and the format a word names.
_WORDS_FOR_A_FILE = frozenset({"file", "filename", "filepath", "path", "csv", "tsv", "txt"})
_A_WORD_S_FORMAT = {"csv": ".csv", "tsv": ".tsv", "txt": ".txt", "text": ".txt"}
#: Words naming where something is written or what is not a file to read: `<output_file>`, `<dir>`, `<missing.csv>`.
_WORDS_FOR_ANOTHER_THING = frozenset({
    "out", "output", "dest", "destination", "target", "dir", "directory", "folder", "url", "pattern", "missing",
    "nonexistent", "absent", "nosuch", "invalid", "malformed", "broken", "bad", "corrupt", "corrupted", "empty",
    "binary", "unreadable"})
#: A text file's own name in a command (`valid.csv`, `data/export.tsv`).
_A_TEXT_FILE_S_NAME = re.compile(r"^[\w./-]*\w\.(csv|tsv|txt)$", re.I)

#: The mark shown as text: itself, escaped as JSON and many languages escape it, or its three bytes read one by one.
_THE_MARK_SHOWN = re.compile(r"﻿|\\u[fF][eE][fF][fF]|ï»¿|\\xef\\xbb\\xbf", re.I)

#: A brief about bytes themselves: its product rightly keeps or refuses what a text reader drops.
_THE_BRIEF_IS_ABOUT_BYTES = re.compile(
    r"\b(?:ASCII|binary|bytes?|hex(?:adecimal)?|code ?points?|invisible characters?|control characters?)\b", re.I)
#: Words that say a product reads text files: a text format, a placeholder naming a file, a file it reads.
_READS_TEXT_FILES = re.compile(
    r"\b(?:csv|tsv|text files?|\.txt)\b|<[^<>]*(?:file|path)[^<>]*>"
    r"|\b(?:reads?|opens?|loads?|parses?|summari[sz]es?|counts?)\s+(?:(?:a|an|the|one|each|its|every|any)\s+)?"
    r"(?:\w+\s+)?files?\b", re.I)

#: Where a command is written in a text: in backquotes, after the word `command`, after a label (`CLI: ...`).
_IN_BACKQUOTES = re.compile(r"`([^`\n]{3,200})`")
_AFTER_COMMAND = re.compile(r"\bcommand\s+(.+?)(?=\s+->|$)", re.I)
_AFTER_A_LABEL = re.compile(r"^(?:(?:AC|CR)-\d+\w*\s+)?[A-Za-z][\w ]{0,24}:\s+(.+)$")
#: An optional part of a usage line: `[--json]`, `[options]`.
_AN_OPTIONAL_PART = re.compile(r"\s*\[[^\[\]]*\]")

#: Words a program may be run behind (`python -m <package>`, `npx <name>`): at most this many before its name.
_MOST_WORDS_BEFORE_THE_PROGRAM = 3


@dataclass(frozen=True)
class Asked:
    """One command the probe runs: where it was written, as written there, as run, and the sample's format."""

    line: str
    criterion: str
    command: str
    argv: tuple[str, ...]
    suffix: str
    from_the_contract: bool = False


def _tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", text.lower()) if t}


def _the_file_s_format(word: str, before: str = "") -> str | None:
    """The suffix of the text format a command word names a file to read of ("" for one of no format); None when it
    names no file to read: an option, a missing file, a file written to, any other value."""
    from app.acceptance import interface_contract as ic

    if before == ">" or ic._AN_OUTPUT_OPTION.match(before or ""):  # noqa: SLF001 - one reading of an output option
        return None
    if ic._A_MISSING_PLACEHOLDER.match(word):  # noqa: SLF001 - one reading of a placeholder
        return None
    if ic._A_FILE_PLACEHOLDER.match(word):  # noqa: SLF001
        return ""
    if found := _A_FILE_OF_A_FORMAT.match(word):
        return found.group("suffix").lower()
    if placeholder := _A_PLACEHOLDER.match(word):
        tokens = _tokens(placeholder.group(1))
        if tokens & _WORDS_FOR_ANOTHER_THING or not tokens & _WORDS_FOR_A_FILE:
            return None
        return next((_A_WORD_S_FORMAT[t] for t in ("csv", "tsv", "txt", "text") if t in tokens), "")
    if not word.startswith("-") and (named := _A_TEXT_FILE_S_NAME.match(word)):
        return None if _tokens(Path(word).stem) & _WORDS_FOR_ANOTHER_THING else "." + named.group(1).lower()
    return None


def _cleaned(command: str) -> str:
    """The command with its optional parts and repeat marks left out (`<file>...`, `[--json]`), and anything after a
    contract's arrow (`<program> <file> -> stdout ...`), which says what it gives, never what it runs."""
    without = _AN_OPTIONAL_PART.sub("", re.split(r"\s+(?:->|→)(?:\s|$)", command)[0])
    without = re.sub(r"(?<=\S)\.\.\.(?=\s|$)", "", without)
    return " ".join(word for word in without.split() if word not in ("...", "…")).strip()


def a_command_on_a_text_file(command: str, unnamed: str = "") -> tuple[list[str], str] | None:
    """(the command's words with its one file to read named by the sample, other placeholders given values, the
    sample's suffix); None when the command reads no single text file, reads standard input, or keeps a value open.
    A file of no format named (`<file>`) is given a sample of the format `unnamed` (the one the brief names)."""
    from app.acceptance import interface_contract as ic

    command = _cleaned(command)
    if not command or ic._reads_standard_input(command):  # noqa: SLF001 - one reading of standard input
        return None
    try:
        words = shlex.split(command)
    except ValueError:
        return None
    found: list[tuple[int, str, str]] = []
    for i, word in enumerate(words):
        prefix, value = (word.split("=", 1)[0] + "=", word.split("=", 1)[1]) if word.startswith("--") and "=" in word \
            else ("", word)
        if (suffix := _the_file_s_format(value, words[i - 1] if i else "")) is not None:
            found.append((i, prefix, suffix))
    if len(found) != 1:
        return None
    at, prefix, suffix = found[0]
    suffix = suffix or unnamed
    words[at] = prefix + SAMPLE_STEM + suffix
    filled, _, _ = ic._with_sample_values(shlex.join(words))  # noqa: SLF001 - a number, a missing file
    if filled is None:
        return None
    return shlex.split(filled), suffix


def _its_name(word: str) -> str:
    return re.sub(r"[-_]", "", Path(word).stem.lower())


def _as_the_product_runs_it(words: list[str], run_as: tuple[str, ...], names: frozenset[str]) -> list[str] | None:
    """The words run through the product's own program where they call it by name (`python -m <package>`, `<package>`,
    `<script>.py`); None when they name no program of the product's."""
    named = {re.sub(r"[-_]", "", name.lower()) for name in names if name}
    for i, word in enumerate(words[:_MOST_WORDS_BEFORE_THE_PROGRAM + 1]):
        if word.startswith("<") or SAMPLE_STEM in word:
            return None
        if _its_name(word) in named:
            return [*run_as, *words[i + 1:]] if run_as else words
    return None


def commands_reading_a_text_file(checks: list[Any], unnamed: str = "") -> list[tuple[Any, str, str]]:
    """(the check, the command run on the sample, the sample's suffix) for each locked command line that reads one
    text file, at most `MOST_LINES`, one per command; a line expecting success first."""
    out: list[tuple[Any, str, str]] = []
    seen: set[str] = set()
    for check in sorted((c for c in checks if getattr(c, "kind", "") == "command"),
                        key=lambda c: getattr(c, "exit_code", 0) != 0):
        read = a_command_on_a_text_file(check.command, unnamed)
        if read is None or (filled := shlex.join(read[0])) in seen:
            continue
        seen.add(filled)
        out.append((check, filled, read[1]))
        if len(out) >= MOST_LINES:
            break
    return out


def _commands_written(text: str, *, in_a_contract_line: bool) -> list[str]:
    """The commands a text writes: in backquotes, and in a contract line also after `command` or a label."""
    found = list(_IN_BACKQUOTES.findall(text))
    if in_a_contract_line:
        found += _AFTER_COMMAND.findall(text)
        if label := _AFTER_A_LABEL.match(text.strip()):
            found.append(label.group(1))
    return [c.strip(" .;,") for c in found]


def _the_texts(root: Path) -> tuple[list[str], list[tuple[str, str]], str]:
    """(the contract's unreadable lines, (criterion, text) of each criterion, the brief kept)."""
    from app.acceptance import interface_contract as ic
    from app.acceptance import suite

    criteria = [(str(c.id), str(c.text)) for c in suite.criteria(root)]
    return ic.the_unreadable_lines(root), criteria, ic.the_brief_kept(root) or ""


def the_commands_to_ask(repo_root: str | Path, run_as: tuple[str, ...], names: frozenset[str]) -> list[Asked]:
    """The commands the probe runs, at most `MOST_LINES`, in the order the module says."""
    from app.acceptance import interface_contract as ic

    root = Path(repo_root)
    asked: list[Asked] = []
    seen: set[tuple[str, ...]] = set()

    def add(item: Asked) -> None:
        if len(asked) < MOST_LINES and item.argv not in seen:
            seen.add(item.argv)
            asked.append(item)

    unreadable, criteria, brief = _the_texts(root)
    locked = ic.the_locked_contract(root)
    unnamed = the_format_named(" ".join([brief, *unreadable, *(t for _, t in criteria),
                                         *(c.line for c in locked if getattr(c, "kind", "") == "command")]))
    for check, filled, suffix in commands_reading_a_text_file(locked, unnamed):
        argv = shlex.split(filled)
        argv = _as_the_product_runs_it(argv, run_as, names) or argv
        add(Asked(check.line, check.criterion, _cleaned(check.command), tuple(argv), suffix, True))
    sources = [(line, (re.match(r"(?:AC|CR)-\d+", line) or [""])[0], True) for line in unreadable]
    sources += [(f"{ident} {text}", ident, False) for ident, text in criteria]
    sources += [(brief, "", False)]
    for text, criterion, in_a_contract_line in sources:
        for command in _commands_written(text, in_a_contract_line=in_a_contract_line):
            read = a_command_on_a_text_file(command, unnamed)
            if read is None:
                continue
            argv = _as_the_product_runs_it(read[0], run_as, names)
            if argv is None and in_a_contract_line and _AFTER_COMMAND.search(text):
                argv = read[0]  # a contract line's own `command`, run as written like a locked one
            if argv is not None:
                add(Asked(text if in_a_contract_line else f"`{_cleaned(command)}`", criterion, _cleaned(command),
                          tuple(argv), read[1]))
    if not asked and run_as and reads_text_files(root):
        add(Asked("the product's own program", "", " ".join(run_as) + " <file>",
                  (*run_as, SAMPLE_STEM + unnamed), unnamed))
    return asked


def the_format_named(text: str) -> str:
    """The text format a product's texts name for its files (".csv", ".tsv"); "" when they name neither or both."""
    named = [suffix for suffix in (".csv", ".tsv") if re.search(rf"\b{suffix[1:]}\b", text, re.I)]
    return named[0] if len(named) == 1 else ""


def reads_text_files(repo_root: str | Path) -> bool:
    """Whether the brief, the criteria or the contract say the product reads text files. Never raises."""
    try:
        from app.acceptance import interface_contract as ic

        root = Path(repo_root)
        unreadable, criteria, brief = _the_texts(root)
        locked = [c.line for c in ic.the_locked_contract(root) if getattr(c, "kind", "") == "command"]
        return any(_READS_TEXT_FILES.search(text) for text in [brief, *unreadable, *locked, *(t for _, t in criteria)])
    except Exception:  # noqa: BLE001 - unknown is no claim
        logger.debug("Could not read whether the product reads text files", exc_info=True)
        return False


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


def _the_program(root: Path) -> tuple[str, tuple[str, ...], frozenset[str]]:
    """(the product's folder, the argv that runs its program, the names it is called by: its project, its package)."""
    from app.acceptance import interface_contract as ic
    from app.stacks import contract

    found = contract.the_pack(root)
    record = (found[1] if found else None) or contract.read(root) or {}
    project = str(record.get("project") or "")
    run_as, names = ic._the_product_s_program(root)  # noqa: SLF001
    return project, run_as, frozenset({*names, project, str(record.get("package") or "")} - {""})


def encoding_mark_report(repo_root: str | Path, *, runner: Any = None) -> tuple[list[dict[str, Any]] | None, str]:
    """(what `encoding_mark_errors` gives, a note for the release when a product that reads text files was not asked:
    `ENCODING_MARK_UNASKED` and why; "" when it was asked or reads none). Never raises."""
    root = Path(repo_root)
    asked: list[Asked] = []
    try:
        from app.acceptance import interface_contract as ic
        from app.acceptance import suite

        if _THE_BRIEF_IS_ABOUT_BYTES.search(ic.the_brief_kept(root) or ""):
            return None, ""
        project, run_as, names = _the_program(root)
        asked = the_commands_to_ask(root, run_as, names)
        if not asked:
            return None, _unasked(root, "no command of the specification, the criteria or the brief names the file "
                                        "it reads by a placeholder (`<file>`) or a text file's name")
        run = runner or suite._sandbox_runner(root)  # noqa: SLF001 - the suite's own runner
        before = ic._what_git_sees_changed(root)  # noqa: SLF001
        errors: list[dict[str, Any]] = []
        codes: list[str] = []
        try:
            for item in asked:
                sample = root / project / (SAMPLE_STEM + item.suffix)
                argv = list(item.argv)
                text = FORMATS[item.suffix].encode("utf-8")
                sample.write_bytes(text)
                plain = run(argv, "test", project) or {}
                sample.write_bytes(MARK_BYTES + text)
                marked = run(argv, "test", project) or {}
                plain_code, marked_code = _code(plain), _code(marked)
                codes.append(f"`{item.command}` exited {'nothing' if plain_code is None else plain_code}")
                if plain_code is None or marked_code is None:
                    continue
                said = {"line": item.line, "criterion": item.criterion, "command": item.command}
                if plain_code == marked_code and (shown := the_mark_shown(_printed(plain), _printed(marked))):
                    errors.append({**said, "kind": "shown", "shown": shown})
                elif plain_code == 0 and marked_code != 0:
                    errors.append({**said, "kind": "not_read", "plain_code": plain_code, "marked_code": marked_code})
        finally:
            for suffix in {item.suffix for item in asked}:
                (root / project / (SAMPLE_STEM + suffix)).unlink(missing_ok=True)
            ic._put_back_what_the_commands_wrote(root, before)  # noqa: SLF001
        if errors:
            return errors, ""
        # Asked only where a command read the sample without the mark: one that is not found, or refuses every file,
        # says nothing of the mark (LF.2085).
        if not any(code.endswith(" exited 0") for code in codes):
            return None, _unasked(root, "no command read a sample text file without the mark (" + "; ".join(codes) + ")")
        return [], ""
    except Exception as error:  # noqa: BLE001 - a check that cannot run says so, and claims nothing
        logger.debug("Could not run the product's commands on a file that begins with a byte order mark", exc_info=True)
        tried = "; ".join(f"`{item.command}`" for item in asked)
        return None, _unasked(root, (f"{tried} could not be run" if tried else "the check could not run")
                              + f" ({type(error).__name__})")


def _unasked(root: Path, why: str) -> str:
    """The release's note for a product that reads text files and was not asked; "" for one that reads none."""
    if not reads_text_files(root):
        return ""
    return (f"{ENCODING_MARK_UNASKED} {why}. Many spreadsheets and editors save a text file with a byte order mark "
            "(U+FEFF) at its start; nothing showed whether this product reads such a file as the same text.")


def encoding_mark_errors(repo_root: str | Path, *, runner: Any = None) -> list[dict[str, Any]] | None:
    """Each command that reads a text file which begins with the mark otherwise than the same file without it:
    {"line", "criterion", "command", "kind": "shown" | "not_read", "shown" | "plain_code" and "marked_code"}.

    None when no command reads such a file, none read the sample without the mark, or the commands cannot run.
    Never raises."""
    return encoding_mark_report(repo_root, runner=runner)[0]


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


__all__ = ["ENCODING_MARK_READ", "ENCODING_MARK_UNASKED", "FORMATS", "MARK", "MOST_LINES", "Asked", "a_command_on_a_text_file",
           "a_defect", "commands_reading_a_text_file", "encoding_mark_description", "encoding_mark_errors",
           "encoding_mark_report", "reads_text_files", "still_raised", "the_commands_to_ask", "the_mark_shown"]
