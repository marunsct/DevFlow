"""How strong is the locked suite? Break the product on purpose and see whether it notices.

Plan item AF (owner decision 2026-10-18). A suite that passes says the product
does what the tests check; it does not say the tests check much. One run's
suite passed 8 of 9 while the product scored 2 of 10 on the hidden tests.

A small textual change to the product's own source - a comparison turned
round, a condition flipped, a constant moved by one - and the suite run the way
the harness runs it. A change no test notices is a behaviour no test holds the
product to.

Where it runs: at release, when criteria pass. The suite is locked against the
scaffold, before anything is built, so at lock time every test fails and no
change could be noticed. The owner's budget: about three changes, and only for
a suite that drives no browser - such a suite runs in seconds, a browser round
in minutes. A change can be equivalent (behave the same), so a survivor is
evidence to read, not proof; the finding is a completion gap, never a block.

`scripts/bench/mutate.py` is the offline version for the loop, over more changes.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.stacks.languages import NOT_THE_PRODUCT

logger = logging.getLogger(__name__)

#: Changes tried at release (owner's budget).
CHANGES_AT_RELEASE = 3

#: Pack kinds whose suite drives a browser, which the release budget leaves out.
BROWSER_KINDS = frozenset({"browser_app", "fullstack"})

#: (pattern, replacement) pairs. Order matters only for reporting.
OPERATORS: list[tuple[str, str]] = [
    (r"===", "!=="),
    (r"!==", "==="),
    (r"(?<![=!<>])==(?!=)", "!="),
    (r"(?<![=!])!=(?!=)", "=="),
    (r"&&", "||"),
    (r"\|\|", "&&"),
    (r"\band\b", "or"),
    (r"\bor\b", "and"),
    (r"\btrue\b", "false"),
    (r"\bfalse\b", "true"),
    (r"\bTrue\b", "False"),
    (r"\bFalse\b", "True"),
    (r">=", "<"),
    (r"<=", ">"),
    (r"(?<![-=>])>(?![=>])", "<="),
    (r"(?<![<=-])<(?![=<])", ">="),
    (r"\+ 1\b", "- 1"),
    (r"- 1\b", "+ 1"),
]

#: Source a product's behaviour lives in.
#: Measured on a Rust run: `.rs` was missing, so the probe found no change to make and the run had no mutation score.
SOURCE_SUFFIXES = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".py", ".rb", ".go", ".java", ".php", ".rs", ".cs"}

#: Directories that are not the product's own source.
SKIPPED_PARTS = NOT_THE_PRODUCT | {"dist", "build", "coverage", ".harness",
                 "tests", "test", "__tests__", "e2e", "acceptance", "docs", "public", "vendor"}

#: File names that are tests or configuration, not behaviour.
SKIPPED_NAME = re.compile(r"(\.test\.|\.spec\.|^test_|_test\.|\.config\.|^conftest\.py$|^setup\.py$)")


def source_files(project: Path, kept: set[str] | frozenset[str] = frozenset()) -> list[Path]:
    """The product's own source: not tests, not configuration, not the harness's kept files.

    `kept` are the pack's runner files (relative to the project), which the
    harness puts back before every suite run - a change there is undone
    before any test sees it.
    """
    from app.analysis.walk import files_under

    files = []
    for path in sorted(files_under(project, SKIPPED_PARTS, skip_hidden=True)):
        relative = path.relative_to(project)
        if not path.is_file() or path.suffix not in SOURCE_SUFFIXES:
            continue
        if relative.as_posix() in kept:
            continue
        if any(part in SKIPPED_PARTS or part.startswith(".") for part in relative.parts[:-1]):
            continue
        if SKIPPED_NAME.search(path.name):
            continue
        # The shared classifier too: measured on one run, RSpec's `spec/app_spec.rb` was changed - a test, by a
        # language's naming this list did not know.
        from app.analysis.file_kinds import is_test

        if is_test(relative.as_posix()):
            continue
        files.append(path)
    return files


def _in_comment_or_string(line: str, column: int) -> bool:
    before = line[:column]
    stripped = before.lstrip()
    if stripped.startswith(("//", "#", "*", "/*")) or "//" in before or " #" in before:
        return True
    return any(before.count(quote) % 2 for quote in ("'", '"', "`"))


def _lines_that_are_not_code(lines: list[str], suffix: str) -> set[int]:
    """The 1-based numbers of lines inside a docstring or a block comment.

    A break there changes nothing the product does, so the suite cannot notice
    it, and the probe reported that as a gap (Initiative AL).
    """
    inside: set[int] = set()
    if suffix == ".py":
        opener = None
        for number, line in enumerate(lines, start=1):
            text = line
            while True:
                if opener is None:
                    positions = [(text.find(q), q) for q in ('"""', "'''") if q in text]
                    if not positions:
                        break
                    at, quote = min(positions)
                    opener = quote
                    inside.add(number)
                    text = text[at + 3:]
                else:
                    inside.add(number)
                    end = text.find(opener)
                    if end == -1:
                        break
                    text = text[end + 3:]
                    opener = None
        return inside
    in_block = False
    for number, line in enumerate(lines, start=1):
        text = line
        if in_block:
            inside.add(number)
            end = text.find("*/")
            if end == -1:
                continue
            in_block, text = False, text[end + 2:]
        start = text.find("/*")
        if start != -1 and "*/" not in text[start + 2:]:
            in_block = True
            inside.add(number)
    return inside


#: Languages whose `<` also opens a tag or a type's parameters (`Vec<Note>`): changing that one only stops the build.
_ANGLE_BRACKET_SUFFIXES = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".rs", ".cs", ".java"}
_TAG_OR_TYPE_OPENED = re.compile(r"<[A-Za-z/>]")

#: Per language: what else a type's opening `<` may be followed by, when it follows a name with no space between
#: (`Result<(`, `::<_`). A comparison is written with a space, or against a number.
#: Measured over 115 stored Rust changes: 88 broke everything, and 80 of those were a `<` or `>` of `::<_, i64>`,
#: `Formatter<'_>`, `Option<&str>`, `Result<(), E>` or a nested type's closing `>`; Java's 46 of 47 were
#: `ResponseEntity<?>` and `new HashMap<>()`.
_TYPE_OPENED_ALSO_BY = {
    ".rs": "_'&([*",
    ".java": "?",
    ".cs": "(",
    ".ts": "_'\"{([",
    ".tsx": "_'\"{([",
}
_A_NAME_ENDS = re.compile(r"[\w:]$")


def _opens_a_bracket(line: str, at: int, suffix: str) -> bool:
    """Whether the `<` at `at` opens a tag or a type's parameters."""
    if _TAG_OR_TYPE_OPENED.match(line, at):
        return True
    following = line[at + 1:at + 2]
    return bool(following) and following in _TYPE_OPENED_ALSO_BY.get(suffix, "") and bool(_A_NAME_ENDS.search(line[:at]))


def _a_tag_or_type_bracket(line: str, match: re.Match, suffix: str = "") -> bool:
    """Whether a matched `<` or `>` is a markup tag's or a type argument's bracket, not a comparison.

    Measured on a React release: 7 of 12 changes turned `<h1`, `</div>` or a tag's closing `>` into a comparison; the
    build broke, every test failed and each change was inconclusive - the probe measured nothing there.
    A `>` closes a bracket when one is open before it on the line, counted in pairs, so a nested type's
    (`Json<Note>)>`) and a tag's after an arrow (`onClick={() => f()}>`) are brackets too.
    """
    text, at = match.group(0), match.start()
    if text == "<":
        return _opens_a_bracket(line, at, suffix)
    if text != ">":
        return False
    if line[:at].strip() in ("", "/"):
        return True  # a multi-line tag's own closing line
    after = line[at + 1:].strip()
    if line[:at].rstrip().endswith(("}", '"', "'")) and (not after or after.startswith(("<", "{"))):
        return True  # `style={{ ... }}>` or `className="x">` ending a tag that began on an earlier line
    open_brackets = 0
    for position in range(at):
        character = line[position]
        if character == "<" and _opens_a_bracket(line, position, suffix):
            open_brackets += 1
        elif character == ">" and open_brackets and line[position - 1:position] not in ("-", "="):
            open_brackets -= 1
    return open_brackets > 0


#: Per language: an operator's text that is not that operator, or whose change cannot build, so the change measures
#: nothing (every test fails). Each: (the text, a pattern the line before it ends with, one the line after it starts
#: with); either may be None. Python's `if __name__ == "__main__"` is left in: over 35 stored changes it broke
#: everything 10 times and was conclusive 25 times (a product started another way).
_NOT_A_CHANGE_THAT_RUNS: dict[str, list[tuple[str, str | None, str | None]]] = {
    ".rs": [
        ("||", r"(?:[(,={]|\bmove)\s*$", None),  # a closure with no parameters: `move || store.list()`, `f(|| x)`
        ("true", None, r"^[\s)]*=>"),  # a match arm's pattern (`Ok(true) =>`): the match would miss a case
        ("false", None, r"^[\s)]*=>"),
    ],
    ".go": [("<", None, r"^-")],  # the channel receive `<-done`
    ".php": [("<", None, r"^\?"), (">", r"\?$", None)],  # `<?php` and `?>`
    ".rb": [("<", r"^\s*class\s+[\w:]+\s*$", None)],  # a superclass: `class App < Sinatra::Base`
}


def _not_a_change_that_runs(line: str, match: re.Match, suffix: str) -> bool:
    for text, before, after in _NOT_A_CHANGE_THAT_RUNS.get(suffix, ()):
        if match.group(0) != text:
            continue
        if (before is None or re.search(before, line[:match.start()])) and (
                after is None or re.match(after, line[match.end():])):
            return True
    return False


def sites(files: list[Path], project: Path) -> list[dict]:
    """Every place an operator applies: file, line, column, the text it replaces and its replacement."""
    found = []
    for path in files:
        try:
            lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        except (OSError, UnicodeDecodeError):
            continue
        not_code = _lines_that_are_not_code(lines, path.suffix)
        for number, line in enumerate(lines, start=1):
            if number in not_code or line.lstrip().startswith(("import ", "from ", "export {", "require(")):
                continue
            for pattern, replacement in OPERATORS:
                for match in re.finditer(pattern, line):
                    if _in_comment_or_string(line, match.start()):
                        continue
                    if path.suffix in _ANGLE_BRACKET_SUFFIXES and _a_tag_or_type_bracket(line, match, path.suffix):
                        continue
                    if _not_a_change_that_runs(line, match, path.suffix):
                        continue
                    found.append({
                        "file": str(path.relative_to(project)), "line": number, "column": match.start(),
                        "original": match.group(0), "replacement": replacement,
                    })
    return found


def spread(candidates: list[dict], count: int) -> list[dict]:
    """`count` sites spread evenly over the list, so every file gets its share."""
    if len(candidates) <= count:
        return candidates
    step = len(candidates) / count
    return [candidates[int(i * step)] for i in range(count)]


#: At most this many more changes are drawn at release, one for each that broke everything (review item 5).
REDRAWS_AT_RELEASE = 3


def until_conclusive(candidates: list[dict], wanted: int, redraws: int,
                     measure: Callable[[dict], dict | None]) -> list[dict]:
    """Each change measured, drawn until `wanted` are conclusive, with at most `redraws` drawn past the first `wanted`.

    `measure` returns a change's record, with `everything_failed` true when every test that passed failed with it -
    the product no longer built or started, so the change says nothing about any test - or None when it could not
    be measured. Either is replaced by another draw while the bound allows. Measured over 115 stored Rust changes: 88
    broke everything, and a run's score rested on 2 conclusive changes of 11.
    """
    first = spread(candidates, wanted)
    chosen = {id(site) for site in first}
    spare = spread([site for site in candidates if id(site) not in chosen], redraws) if redraws > 0 else []
    queue, measured = list(first), []
    while queue:
        record = measure(queue.pop(0))
        if record is not None:
            measured.append(record)
        if (record is None or record.get("everything_failed")) and spare:
            queue.append(spare.pop(0))
    return measured


def the_base(conclusive: int, tried: int, score: float | None = None) -> str:
    """What a mutation score rests on, said beside it: `0.62 over 8 conclusive of 13 tried`."""
    said = "no score" if score is None else f"{score:g}"
    return f"{said} over {conclusive} conclusive change(s) of {tried} tried"


def apply(project: Path, site: dict) -> bytes:
    """Make the change in place; return the file's original bytes.

    Bytes both ways: reading as text turned a CRLF file into an LF one on the
    way back.
    """
    path = project / site["file"]
    original = path.read_bytes()
    before = _modified_at(path)
    lines = original.decode("utf-8").splitlines(keepends=True)
    line = lines[site["line"] - 1]
    column, length = site["column"], len(site["original"])
    lines[site["line"] - 1] = line[:column] + site["replacement"] + line[column + length:]
    path.write_bytes("".join(lines).encode("utf-8"))
    _seen_as_new(path, before)
    return original


#: Per source suffix: the compiled copies a language's runtime keeps of a file beside it, trusted while the file's time
#: and size are unchanged. Python's bytecode keys on the time to the second and the size, so two changes of the same
#: size written within one second share one cached copy.
_COMPILED_COPIES: dict[str, Callable[[Path], list[Path]]] = {
    ".py": lambda path: sorted((path.parent / "__pycache__").glob(f"{path.stem}.*.pyc")),
}


def _modified_at(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def _seen_as_new(path: Path, before: float) -> None:
    """A file just rewritten made to read as new to any cache: its time moved past both its last version's and now,
    and the compiled copies its runtime keeps beside it removed. Never raises.

    Measured on one release: a library's `False` made `True` was reported unnoticed by the locked suite, while the
    same change made by hand failed 15 tests. A change of the same size as the one before it, written within the same
    second, ran the earlier change's bytecode.
    """
    import os
    import time

    later = max(before, time.time()) + 2
    try:
        os.utime(path, (later, later))
    except OSError:
        pass
    try:
        for compiled in _COMPILED_COPIES.get(path.suffix, lambda _: [])(path):
            compiled.unlink(missing_ok=True)
    except OSError:
        pass


#: Where a probe in progress is written down, and the bytes it will put back.
JOURNAL = ".harness/mutation-in-flight.json"
BACKUP = ".harness/mutation-backup"


def _journal_before_writing(root: Path, path: Path) -> bytes:
    """Write down that `path` is about to be changed; its original bytes.

    A process that dies between the change and the restore leaves a broken
    product that nothing else would notice. The journal and a byte copy are
    written first, so the next entry to the release puts the file back.
    """
    import hashlib
    import json

    original = path.read_bytes()
    backup = root / BACKUP / hashlib.sha256(str(path).encode()).hexdigest()[:16]
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_bytes(original)
    (root / JOURNAL).write_text(json.dumps({
        "file": str(path.relative_to(root)),
        "sha256": hashlib.sha256(original).hexdigest(),
        "backup": str(backup.relative_to(root)),
    }), encoding="utf-8")
    return original


def _journal_before_changing(root: Path, project: Path, site: dict) -> bytes:
    """Write down what is about to be changed, then change it; the original bytes."""
    original = _journal_before_writing(root, project / site["file"])
    apply(project, site)
    return original


def _restore_and_close_the_journal(root: Path, path: Path, original: bytes) -> None:
    import shutil

    changed_at = _modified_at(path)
    path.write_bytes(original)
    # Put back with a time past both the change and now. A cache that trusts a file's size and time to the second -
    # Python's compiled bytecode is one - took a change of the same size, undone within the same second, for the
    # original: measured on one run, the product ran a change already undone and failed 14 of 17 tests whose code
    # was clean.
    _seen_as_new(path, changed_at)
    (root / JOURNAL).unlink(missing_ok=True)
    shutil.rmtree(root / BACKUP, ignore_errors=True)


def restore_an_interrupted_probe(repo_root: str | Path) -> bool:
    """Put back a file a probe changed and did not restore; whether it did.

    Called when the release is entered: a worker that died mid-probe (a deploy,
    a crash) left the deliberate break in the workspace, and orphan recovery
    re-enters the release on the broken tree (Initiative AL).
    """
    import json

    root = Path(repo_root)
    journal = root / JOURNAL
    if not journal.is_file():
        return False
    try:
        note = json.loads(journal.read_text(encoding="utf-8"))
        original = (root / note["backup"]).read_bytes()
        _restore_and_close_the_journal(root, root / note["file"], original)
    except (OSError, ValueError, KeyError):
        logger.warning("A suite-strength probe was interrupted and could not be undone", exc_info=True)
        return False
    logger.warning("A suite-strength probe was interrupted; %s was put back as it was", note["file"])
    return True


def passing(result: Any) -> set[str]:
    """The names of the tests a suite result says passed."""
    report = getattr(result, "report", None)
    tests = getattr(report, "tests", None) or []
    return {getattr(t, "name", str(t)) for t in tests if getattr(t, "outcome", "") == "passed"}


def what_the_suite_does_not_notice(repo_root: str | Path, count: int = CHANGES_AT_RELEASE, *, run: Any = None,
                                   redraws: int = REDRAWS_AT_RELEASE) -> list[str]:
    """A completion gap for each deliberate change no locked test noticed; [] when none, or it cannot run.

    Changes the workspace in place, one at a time, and puts each file back
    before the next - the release is the run's last step, with nothing else
    writing. `run` is the suite runner, `app.acceptance.suite.run` by default.
    A change that turns every passing test red measured nothing; another is drawn in its place, at most `redraws`
    more (`until_conclusive`), and each gap says how many conclusive changes it is one of.
    """
    try:
        from app.acceptance import suite
        from app.stacks import contract

        root = Path(repo_root)
        restore_an_interrupted_probe(root)
        found = contract.the_pack(root)
        if found is None or found[0].kind in BROWSER_KINDS or not suite.is_locked(root):
            return []
        run = run or (lambda: suite.run(root, save=False))
        project = root / str(found[1].get("project") or "")
        held = passing(run())
        if not held:
            return []
        candidates = sites(source_files(project, set(found[0].kept_files)), project)
    except Exception:  # noqa: BLE001 - the release says nothing it cannot measure
        logger.debug("Could not probe the suite's strength", exc_info=True)
        return []

    def measure(site: dict) -> dict | None:
        original = _journal_before_changing(root, project, site)
        try:
            noticed = held - passing(run())
        except Exception:  # noqa: BLE001 - an unmeasured change is no finding
            logger.debug("A probe of the suite failed to run", exc_info=True)
            return None
        finally:
            _restore_and_close_the_journal(root, project / site["file"], original)
        return {**site, "noticed": bool(noticed), "everything_failed": noticed == held}

    # Each probe's run rewrites the runner's report; the project is handed over with the report of the product as it
    # is, never of the last deliberate change tried (a library was delivered with a report of 10 failures it lacked).
    report = suite._the_report(root)
    kept = report.read_bytes() if report is not None and report.is_file() else None
    try:
        measured = until_conclusive(candidates, count, redraws, measure)
    finally:
        if kept is not None:
            report.write_bytes(kept)
    conclusive =[m for m in measured if not m["everything_failed"]]
    survived = [m for m in conclusive if not m["noticed"]]
    base = f"one of {len(conclusive)} conclusive change(s) of {len(measured)} tried"
    gaps = [
        f"The locked suite did not notice the product changed: `{m['file']}` line {m['line']}, "
        f"`{m['original']}` made `{m['replacement']}`, and every test that passed still passed ({base}). "
        "No test holds the product to that behaviour (or the change behaves the same)."
        for m in survived
    ]
    logger.info("Suite strength at release: %d of %d conclusive deliberate change(s) went unnoticed; %d of %d tried "
                "broke everything and measured nothing", len(survived), len(conclusive),
                len(measured) - len(conclusive), len(measured))
    return gaps
