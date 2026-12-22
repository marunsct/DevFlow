"""The locked suite strengthened once, by added tests only, before its last lock (combined plan 12-22, item 2, arm A).

Behind `LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK`, off until measured.

The acceptance suite is written from the specification and locked before any code exists, and no later stage may add to
it: `mutation_guided` turns a deliberate change no test notices into a request for a unit test, and says "the locked
suite stays as it is". Measured over 1,165 runs, the locked suite noticed about 0.64 of the deliberate changes, and the
figure never moved; the weakest families sat at 0.37 to 0.46. Feeding the changes a suite misses back to its writer,
for a few rounds, raised the same score to 0.89 on a local model in published work; the same work warns that a test
written against the code as it stands can hold the product to what it happens to do rather than to what it should.

So, once per run, when the whole locked suite first passes in full on the built product:

1. The release's deliberate-change probe (`app.acceptance.mutation`) runs on the locked suite: a comparison turned
   round, a condition flipped, a constant moved by one, one at a time, each put back. A change every test still passes
   with is one no test holds the product to.
2. Up to `MOST_ROUNDS` times, the suite's writer (the testing role writing the suite) is shown the changes still
   unnoticed and may add test files beside the suite's. It may not change any file already locked: a changed one is
   put back. Nor the product's code: a change there is put back too.
3. Each added test is kept only when it passes on the product as built, fails with one of the changes applied, and
   quotes, in its own text, the comment lines just above it or its file's head, a sentence of the brief or a line of
   the interface contract (`quoted`: checked against the texts themselves). Any other is cut from its file, and
   counted by why.
4. What is kept joins the locked suite: the suite is locked again, as a new version (`suite.lock`), so the release and
   every later run of the suite run it.

The record (`RECORD_KIND`, and the suite's own state under `KEY`) says, per run: the changes tried and how many were
conclusive, the tests offered, kept and refused by reason, and the score before and after - what the frozen week reads.

A suite whose run takes longer than `MOST_SECONDS_A_RUN` is not strengthened (said in the record): each round runs the
suite once on the product and once per change still unnoticed. A browser suite is taken when it is that quick; most are
not, and are named so. Nothing here names a language, a framework or a runner: the tests are read in their language
by `app.analysis.shared_store_tests.tests_in`, and what the runner reported is read from its report.
"""
from __future__ import annotations

import hashlib
import logging
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

NAME = "LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK"
#: Off in code like every switch; the compose file and each run's own setting decide.
ON_BY_DEFAULT = False
#: What the admin page says this switch does.
explanation = ("Once per run, when the locked acceptance suite first passes in full, the deliberate changes it does "
               "not notice are shown to its writer, who may only add tests, for up to four rounds. A test is kept "
               "only if it passes on the product, fails with a change, and quotes the brief or the interface "
               "contract; what is kept is locked with the suite.")

#: How each record of the step begins; the switch-firing check reads it.
SAID = "The locked suite was strengthened by added tests before its last lock"
#: The transcript record of each run's step.
RECORD_KIND = "suite_strengthened"
#: Where the step keeps its progress and its result, in the suite's own state (`suite.STATE_FILE`).
KEY = "strengthened_before_lock"

#: Rounds of added tests, at most (the published method converged in about four).
MOST_ROUNDS = 4
#: Conclusive changes wanted from the probe, and how many more may be drawn for changes that broke everything.
CHANGES_TRIED = 10
REDRAWS = 5
#: Unnoticed changes one round's request names, at most; every one still unnoticed is tried against what it offers.
MOST_ASKED_PER_ROUND = 4
#: Unnoticed changes carried into the rounds, at most: each costs one suite run a round.
MOST_SURVIVORS = 8
#: A suite whose run on the product takes longer than this is not strengthened (most browser suites).
MOST_SECONDS_A_RUN = 60
#: The whole step's wall time, after which no further round starts.
MOST_MINUTES = 45
#: A quote is this many words of one sentence of the brief or one line of the contract running on, or the whole of a
#: shorter one of at least `LEAST_QUOTED_WORDS`.
QUOTE_WORDS = 6
LEAST_QUOTED_WORDS = 4
#: How much longer than the unchanged run a run with a change may take before it is cut off.
CHANGE_RUN_FACTOR = 3
LEAST_SECONDS_FOR_A_CHANGE = 60

#: Why an offered test was refused.
NEVER_RAN = "never_ran"
FAILS_ON_THE_PRODUCT = "fails_on_the_product"
QUOTES_NOTHING = "quotes_nothing"
NOTICES_NO_CHANGE = "notices_no_change"
COULD_NOT_BE_CUT = "could_not_be_cut_from_its_file"
BROKE_A_LOCKED_TEST = "broke_a_locked_test"
#: Files, not tests: a locked file or a product file the writer changed, put back.
CHANGED_A_LOCKED_FILE = "changed_a_locked_file"
CHANGED_THE_PRODUCT = "changed_the_product"


def enabled() -> bool:
    return is_on(NAME, ON_BY_DEFAULT)


class StillVisiting(Exception):
    """The writer's visit paused (an approval) or is to be retried: the node returns `update` and comes back."""

    def __init__(self, update: dict[str, Any]):
        super().__init__("the suite's writer has not finished")
        self.update = update


# --- quotes ------------------------------------------------------------------------------------------------------------

_A_WORD = re.compile(r"[a-z0-9]+")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=\S)")
_A_LIST_MARK = re.compile(r"^\s*(?:[-*+>#]+|\d+[.)])\s+")
#: The criterion ids a contract line starts with (`AC-3 GET /x -> 200`): the harness's tag, not the line's words.
_ITS_CRITERIA = re.compile(r"^\s*(?:(?:AC|CR)-\d+[\s,:]*)+")


def _words(text: str) -> list[str]:
    return _A_WORD.findall(str(text or "").lower())


def sources(brief: str, contract: Iterable[str] = ()) -> list[str]:
    """The sentences of the brief and the lines of the interface contract a test may quote, each as written."""
    found: list[str] = []
    for line in str(brief or "").splitlines():
        line = _A_LIST_MARK.sub("", line).strip()
        found.extend(part.strip() for part in _SENTENCE_END.split(line) if part.strip())
    found.extend(_ITS_CRITERIA.sub("", str(line)).strip() for line in contract or () if str(line).strip())
    return [text for text in dict.fromkeys(found) if len(_words(text)) >= LEAST_QUOTED_WORDS]


def quoted(text: str, quotable: Sequence[str]) -> str:
    """The sentence or contract line `text` quotes, as written there; "" when it quotes none.

    A quote is `QUOTE_WORDS` words of one source running on in the same order (case, punctuation and spacing aside),
    or the whole of a shorter source. Checked against the sources themselves: a sentence the brief does not hold is no
    quote, however it is introduced.
    """
    said = _words(text)
    if not said:
        return ""
    grams: dict[int, set[tuple[str, ...]]] = {}
    for source in quotable:
        words = _words(source)
        size = min(len(words), QUOTE_WORDS)
        if size < LEAST_QUOTED_WORDS:
            continue
        if size not in grams:
            grams[size] = {tuple(said[i:i + size]) for i in range(len(said) - size + 1)}
        if any(tuple(words[i:i + size]) in grams[size] for i in range(len(words) - size + 1)):
            return source
    return ""


# --- the tests a file adds ---------------------------------------------------------------------------------------------

#: A line above a test that belongs to it: a comment, or an annotation or attribute (`@Test`, `#[test]`, `[Fact]`).
_A_LEADING_LINE = re.compile(r"^\s*(?:#|//|/\*|\*|--|@|\[[A-Z]\w*)")
#: A line at a test's own indent that closes it: `});`, `}`, `end`, `)`.
_A_CLOSING_LINE = re.compile(r"^\s*(?:[})\]]|end\b)")


@dataclass
class Offered:
    """One test the writer added: its file (workspace-relative), its name, its text, and where it sits in the file."""

    file: str
    name: str
    text: str
    #: (first line, last line), 0-based and inclusive, of the test and the comment lines above it; None when the
    #: file's language is not read, so the test can only go with its whole file.
    lines: tuple[int, int] | None = None
    outcome: str = ""  # passed | failed | "" (never reported)
    notices: list[str] = field(default_factory=list)
    quote: str = ""
    refused: str = ""


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _own_lines(lines: list[str], start: int, end: int) -> int:
    """The last line of the test opening at `start` (before `end`, where the next begins): where its indent closes."""
    opening = _indent(lines[start])
    last = start
    for number in range(start + 1, end):
        line = lines[number]
        if not line.strip():
            continue
        if _indent(line) > opening:
            last = number
            continue
        if _indent(line) == opening and _A_CLOSING_LINE.match(line):
            last = number
        break
    return last


def tests_added(root: Path, relative: str) -> list[Offered]:
    """The tests a new suite file declares, each with its own text and the comment lines just above it."""
    from app.analysis.shared_store_tests import tests_in

    try:
        text = (root / relative).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    found = tests_in(relative, text)
    lines = text.splitlines()
    starts = [text.count("\n", 0, test.start) for test in found]
    regions = []
    for at, start in enumerate(starts):
        end = starts[at + 1] if at + 1 < len(starts) else len(lines)
        last = _own_lines(lines, start, end) if start < len(lines) else start
        first = start
        while first > 0 and lines[first - 1].strip() and _A_LEADING_LINE.match(lines[first - 1]):
            first -= 1
        regions.append((first, last))
    # The file's head - its docstring or comments before the first test - holds what every test in it is held to.
    head = "\n".join(lines[:regions[0][0]]) if regions else ""
    return [Offered(file=relative, name=test.name, text=f"{head}\n" + "\n".join(lines[first:last + 1]),
                    lines=(first, last)) for test, (first, last) in zip(found, regions)]


def _same_test(declared: str, reported: str) -> bool:
    from app.analysis.stand_in_tests import bare_name

    declared, reported = str(declared or "").strip(), str(reported or "").strip()
    return bool(declared) and (declared == reported or reported.endswith(declared) or bare_name(reported) == declared
                               or bare_name(declared) == bare_name(reported) != "")


def _reported(test: Offered, tests: Sequence[Any]) -> Any:
    """What the runner reported for an offered test, or None: by its name, and its file where names repeat."""
    named = [t for t in tests if _same_test(test.name, getattr(t, "name", ""))]
    if len(named) > 1:
        stem = Path(test.file).stem
        in_its_file = [t for t in named if stem in " ".join(str(getattr(t, k, "") or "") for k in ("file", "suite", "within"))]
        named = in_its_file or named
    return named[0] if named else None


# --- the request -------------------------------------------------------------------------------------------------------

def _a_change(site: dict) -> str:
    return (f"- `{site['file']}` line {site['line']}: `{site['original']}` made `{site['replacement']}`; the line reads: "
            f"{str(site.get('text') or '').strip()}")


def request_text(round_: int, changes: Sequence[dict], *, brief: str, contract: Sequence[str],
                 criteria: Sequence[str], suite_files: Sequence[str], refused_before: Sequence[str] = ()) -> str:
    """What the suite's writer is asked in one round: add tests only, each holding a quoted line of the brief or contract."""
    parts = [
        f"--- Strengthening the locked acceptance suite (round {round_} of at most {MOST_ROUNDS}) ---",
        "The locked acceptance suite passes in full on the built product. The harness then changed the product's own "
        "code on purpose, one small change at a time, and put each change back. Every test in the suite still passed "
        "with each change below, so no test holds the product to what that line decides:",
        *(_a_change(site) for site in changes),
        "",
        "Add tests that would notice these changes. The rules, each checked by the harness:",
        "1. Add new test files only, in the suite's folder beside the files below, named as they are so that the "
        "suite's runner collects them, and use the product the way those tests already do. Do not change, rename or "
        "remove any file already in the suite, and do not change the product's code: such a change is put back and "
        "counts for nothing. A new file that holds no test and that no kept test uses is removed.",
        "2. Each new test must pass on the product as it is now, and fail when one of the changes above is made.",
        "3. Each new test quotes, word for word, in a comment or docstring inside it, just above it or at the top of "
        "its file, the sentence of the brief or the line of the interface contract it holds the product to. Hold the product only to what the "
        "brief or the contract says, never to what its code happens to do: a test that quotes neither is refused.",
        "4. When a change cannot alter anything the brief or the contract describes, write no test for it.",
        "5. Name each test with the criterion it belongs to, as the suite's tests are named (for example `[AC-3]`).",
    ]
    if refused_before:
        parts += ["", "--- Refused in the last round, and why ---", *refused_before]
    parts += ["", "--- The suite's files ---", *suite_files]
    if criteria:
        parts += ["", "--- The criteria ---", *criteria]
    if contract:
        parts += ["", "--- The interface contract ---", *contract]
    parts += ["", "--- The brief ---", str(brief or "").strip()]
    return "\n".join(parts)


_WHY = {
    NEVER_RAN: "the suite's runner never ran it (not collected, or its file did not load)",
    FAILS_ON_THE_PRODUCT: "it fails on the product as built",
    QUOTES_NOTHING: "it quotes no sentence of the brief and no line of the interface contract",
    NOTICES_NO_CHANGE: "it still passes with every change made",
    COULD_NOT_BE_CUT: "it could not be kept apart from a refused test in its file",
    BROKE_A_LOCKED_TEST: "with it in the suite, a locked test that passed failed",
}


# --- the suite's state -------------------------------------------------------------------------------------------------

def _record(root: Path) -> dict[str, Any]:
    from app.acceptance import suite

    return dict(suite._state(root).get(KEY) or {})  # noqa: SLF001 - the suite's own record


def _save(root: Path, record: dict[str, Any]) -> None:
    from app.acceptance import suite

    state = suite._state(root)  # noqa: SLF001
    state[KEY] = record
    suite._save_state(root, state)  # noqa: SLF001


def _unlock(root: Path) -> None:
    from app.acceptance import suite

    suite.unlock(root)


def _lock_again_as(root: Path, checksums: dict[str, str]) -> None:
    """The lock as it was, with nothing added: the same checksums, every file as locked (`suite.restore`)."""
    from app.acceptance import suite

    state = suite._state(root)  # noqa: SLF001
    state["lock"] = dict(checksums)
    suite._save_state(root, state)  # noqa: SLF001
    suite.restore(root)


def _digest(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def tried_for(root: str | Path) -> str:
    """The product measurement the step last started on (its fingerprint), "" when it never did."""
    return str(_record(Path(root)).get("tried_for") or "")


def is_done(root: str | Path) -> bool:
    return _record(Path(root)).get("status") == "done"


def in_flight(root: str | Path) -> bool:
    """Whether a strengthening was started and not finished: probed, or a round under way."""
    record = _record(Path(root))
    return record.get("status") == "strengthening" or bool(record.get("visiting"))


def put_back_the_lock(root: str | Path) -> None:
    """After a failure: the suite as last locked, and the step closed so it is not tried again. Never raises."""
    try:
        root = Path(root)
        record = _record(root)
        from app.acceptance import suite

        if not suite.is_locked(root) and record.get("locked"):
            _lock_again_as(root, record["locked"])
        if record.get("status") == "strengthening" or record.get("visiting"):
            record.pop("visiting", None)
            record["skipped"] = "it failed part way; the suite stands as last locked"
            _finish(root, record)
    except Exception:  # noqa: BLE001 - the release reads the suite as it is
        logger.debug("Could not put the suite's lock back", exc_info=True)


# --- running the suite -------------------------------------------------------------------------------------------------

def _passing(result: Any) -> set[str]:
    from app.acceptance.mutation import passing

    return passing(result)


def _tests(result: Any) -> list[Any]:
    return list(getattr(getattr(result, "report", None), "tests", None) or [])


def passes_in_full(result: Any) -> bool:
    """Whether a run of the suite reached its tests and none of them failed."""
    tests = _tests(result)
    return (bool(getattr(result, "ran", True)) and not getattr(result, "unmeasured", "") and bool(tests)
            and all(getattr(t, "outcome", "") in ("passed", "skipped") for t in tests)
            and any(getattr(t, "outcome", "") == "passed" for t in tests))


@dataclass
class _Context:
    root: Path
    project: Path
    run: Callable[[], Any]
    allowed: int
    started: float
    most_minutes: float

    def out_of_time(self, record: dict[str, Any]) -> bool:
        return (float(record.get("seconds") or 0) + time.monotonic() - self.started) > self.most_minutes * 60

    def with_the_change(self, site: dict) -> Any | None:
        """The suite's run with one change made, the file put back whatever happens; None when it could not run."""
        from app.acceptance import mutation
        from app.tools.sandbox import capped

        original = mutation._journal_before_changing(self.root, self.project, site)
        try:
            with capped(self.allowed):
                return self.run()
        except Exception:  # noqa: BLE001 - an unmeasured change is no finding
            logger.debug("A change could not be measured", exc_info=True)
            return None
        finally:
            mutation._restore_and_close_the_journal(self.root, self.project / site["file"], original)


def _site_key(site: dict) -> str:
    return f"{site['file']}:{site['line']}:{site['column']}:{site['original']}>{site['replacement']}"


def _with_its_line(project: Path, site: dict) -> dict:
    try:
        text = (project / site["file"]).read_text(encoding="utf-8").splitlines()[site["line"] - 1]
    except (OSError, UnicodeDecodeError, IndexError):
        text = ""
    return {key: site[key] for key in ("file", "line", "column", "original", "replacement")} | {"text": text}


def _probe(ctx: _Context, held: set[str], kept_files: set[str], changes: int) -> list[dict]:
    """Each change measured against the locked suite, drawn until `changes` are conclusive (`mutation.until_conclusive`)."""
    from app.acceptance import mutation

    candidates = mutation.sites(mutation.source_files(ctx.project, kept_files), ctx.project)
    try:
        from app.acceptance import mutation_equivalents

        candidates = mutation_equivalents.without_the_known(ctx.root, ctx.project, candidates)
    except Exception:  # noqa: BLE001 - every change stays a candidate
        logger.debug("Could not leave out the changes judged equivalent before", exc_info=True)
    # An operator's change before a `true`/`false` swap: most swaps no test noticed were a framework's flag (LF.1725).
    swaps = {"true", "false", "True", "False"}
    operators = [site for site in candidates if site["original"] not in swaps]
    candidates = operators if len(operators) >= changes else candidates

    def measure(site: dict) -> dict | None:
        after = ctx.with_the_change(site)
        if after is None:
            return None
        noticed = held - _passing(after)
        return {**_with_its_line(ctx.project, site), "noticed": bool(noticed), "everything_failed": noticed == held}

    return mutation.until_conclusive(candidates, changes, REDRAWS, measure)


# --- one round ---------------------------------------------------------------------------------------------------------

def _put_back_what_may_not_change(root: Path, locked: dict[str, str], product: dict[str, bytes],
                                  product_files: Callable[[], list[Path]]) -> dict[str, int]:
    """Every locked suite file and every product source file as they were; how many of each the visit had changed."""
    from app.acceptance import suite

    snapshot = root / suite.SNAPSHOT_DIR
    counts = {CHANGED_A_LOCKED_FILE: 0, CHANGED_THE_PRODUCT: 0}
    for relative, wanted in locked.items():
        target, source = root / relative, snapshot / relative
        if _digest(target) == wanted or not source.is_file():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        counts[CHANGED_A_LOCKED_FILE] += 1
    now = {path.relative_to(root).as_posix(): path for path in product_files()}
    for relative, original in product.items():
        path = root / relative
        try:
            same = path.read_bytes() == original
        except OSError:
            same = False
        if not same:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(original)
            counts[CHANGED_THE_PRODUCT] += 1
    for relative, path in now.items():
        if relative not in product:
            path.unlink(missing_ok=True)
            counts[CHANGED_THE_PRODUCT] += 1
    return counts


def _cut(root: Path, relative: str, refused: list[Offered]) -> None:
    """The refused tests taken out of their file, each with the comment lines above it."""
    path = root / relative
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    for test in sorted(refused, key=lambda t: t.lines[0], reverse=True):  # type: ignore[index]
        first, last = test.lines  # type: ignore[misc]
        if last + 1 < len(lines) and not lines[last + 1].strip():
            last += 1
        del lines[first:last + 1]
    path.write_text("".join(lines), encoding="utf-8")


def _offered(root: Path, new_files: list[str], tests: Sequence[Any], named_before: set[str]) -> list[Offered]:
    """Every test the new files add: as their language reads them, and any other new name the runner reported."""
    offered: list[Offered] = []
    unread: list[str] = []
    for relative in new_files:
        found = tests_added(root, relative)
        offered.extend(found)
        if not found:
            unread.append(relative)
    matched = {id(r) for test in offered if (r := _reported(test, tests)) is not None}
    for reported in tests:
        name = str(getattr(reported, "name", "") or "")
        if id(reported) in matched or name in named_before or not unread:
            continue
        where = " ".join(str(getattr(reported, k, "") or "") for k in ("file", "suite", "within"))
        home = next((f for f in unread if Path(f).stem in where), unread[0] if len(unread) == 1 else "")
        text = "\n".join((root / f).read_text(encoding="utf-8", errors="replace") for f in ([home] if home else unread))
        offered.append(Offered(file=home or unread[0], name=name, text=text, lines=None))
    return offered


def _a_round(ctx: _Context, record: dict[str, Any], round_: int, quotable: Sequence[str]) -> dict[str, Any]:
    """Judge what the writer added in one round, keep what holds, cut the rest; the round's record."""
    from app.acceptance import suite

    root = ctx.root
    locked: dict[str, str] = dict(record.get("locked") or {})
    refused: dict[str, int] = {}
    said: list[str] = []
    new_files = [p.relative_to(root).as_posix() for p in suite.suite_files(root)
                 if p.relative_to(root).as_posix() not in locked]
    if not new_files:
        return {"round": round_, "offered": 0, "kept": 0, "refused": refused, "kept_tests": [], "said": said}
    held = set(record.get("held") or [])
    result = ctx.run()
    tests = _tests(result)
    offered = _offered(root, new_files, tests, set(record.get("named") or []))

    def remove_all(reason: str) -> dict[str, Any]:
        for relative in new_files:
            (root / relative).unlink(missing_ok=True)
        refused[reason] = refused.get(reason, 0) + max(1, len(offered))
        said.append(f"- every test added in {', '.join(new_files)}: {_WHY[reason]}")
        return {"round": round_, "offered": len(offered), "kept": 0, "refused": refused, "kept_tests": [], "said": said}

    if held - _passing(result):
        return remove_all(BROKE_A_LOCKED_TEST)
    for test in offered:
        reported = _reported(test, tests)
        test.outcome = str(getattr(reported, "outcome", "") or "") if reported is not None else ""
        test.quote = quoted(test.text, quotable)
    candidates = [test for test in offered if test.outcome == "passed" and test.quote]
    survivors: list[dict] = list(record.get("survivors") or [])
    if candidates:
        for site in survivors:
            after = ctx.with_the_change(site)
            if after is None:
                continue
            for test in candidates:
                reported = _reported(test, _tests(after))
                if reported is None or getattr(reported, "outcome", "") != "passed":
                    test.notices.append(_site_key(site))
    for test in offered:
        test.refused = (NEVER_RAN if not test.outcome else FAILS_ON_THE_PRODUCT if test.outcome != "passed"
                        else QUOTES_NOTHING if not test.quote else NOTICES_NO_CHANGE if not test.notices else "")
    _keep_what_holds(root, new_files, offered)
    if any(not test.refused for test in offered) and any(test.refused for test in offered):
        _verify_the_cut(ctx, new_files, offered, held)
    kept = [test for test in offered if not test.refused]
    if not kept:
        for relative in new_files:
            (root / relative).unlink(missing_ok=True)
    _without_files_no_kept_test_uses(root, new_files, offered)
    for test in offered:
        if test.refused:
            refused[test.refused] = refused.get(test.refused, 0) + 1
            said.append(f"- `{test.name}` in `{test.file}`: {_WHY[test.refused]}")
    noticed = {key for test in kept for key in test.notices}
    record["survivors"] = [site for site in survivors if _site_key(site) not in noticed]
    record["killed"] = [*(record.get("killed") or []), *sorted(noticed)]
    return {"round": round_, "offered": len(offered), "kept": len(kept), "refused": refused,
            "kept_tests": [f"{t.file}::{t.name}" for t in kept], "said": said}


def _keep_what_holds(root: Path, new_files: list[str], offered: list[Offered]) -> None:
    """Each new file with its refused tests cut out; a file left with none it keeps is removed."""
    for relative in new_files:
        mine = [test for test in offered if test.file == relative]
        refused = [test for test in mine if test.refused]
        if not mine or not refused:
            continue  # a helper the kept tests may use, or a file whose tests all hold
        if len(refused) == len(mine):
            (root / relative).unlink(missing_ok=True)
            continue
        if any(test.lines is None for test in mine):
            (root / relative).unlink(missing_ok=True)
            for test in mine:
                test.refused = test.refused or COULD_NOT_BE_CUT
            continue
        _cut(root, relative, refused)


def _without_files_no_kept_test_uses(root: Path, new_files: list[str], offered: list[Offered]) -> None:
    """A new file that holds no test is kept only when a file with a kept test names it (a helper it uses); a script
    the writer left behind to try the product out is not locked into the suite."""
    holding = {test.file for test in offered if not test.refused}
    texts = [(root / f).read_text(encoding="utf-8", errors="replace") for f in holding if (root / f).is_file()]
    for relative in new_files:
        if relative in {test.file for test in offered} or not (root / relative).is_file():
            continue
        stem = re.escape(Path(relative).stem)
        if not any(re.search(rf"(?<![\w-]){stem}(?![\w-])", text) for text in texts):
            (root / relative).unlink(missing_ok=True)


def _verify_the_cut(ctx: _Context, new_files: list[str], offered: list[Offered], held: set[str]) -> None:
    """After a cut, every kept test and every locked one still passes; a file whose kept tests do not is removed."""
    for _ in range(2):
        kept = [test for test in offered if not test.refused]
        if not kept:
            return
        result = ctx.run()
        tests = _tests(result)
        lost = [test for test in kept
                if getattr(_reported(test, tests), "outcome", "") != "passed"]
        if not lost and not (held - _passing(result)):
            return
        files = {test.file for test in lost} or set(new_files)
        for relative in files:
            (ctx.root / relative).unlink(missing_ok=True)
        for test in offered:
            if test.file in files and not test.refused:
                test.refused = COULD_NOT_BE_CUT
    for test in offered:
        test.refused = test.refused or COULD_NOT_BE_CUT
    for relative in new_files:
        (ctx.root / relative).unlink(missing_ok=True)


# --- the step ----------------------------------------------------------------------------------------------------------

Ask = Callable[[str, int], None]


def strengthen(
    repo_root: str | Path, *, brief: str, contract: Sequence[str] = (), ask: Ask,
    run: Callable[[], Any] | None = None, rounds: int = MOST_ROUNDS, changes: int = CHANGES_TRIED,
    most_seconds: float = MOST_SECONDS_A_RUN, most_minutes: float = MOST_MINUTES, resuming: bool = False,
    measured_as: str = "",
) -> dict[str, Any]:
    """Strengthen the locked suite once; the step's record (also kept in the suite's state under `KEY`).

    `ask(request_text, round)` is the suite's writer: it adds files to the workspace, or raises `StillVisiting` when its
    visit paused. `run` runs the locked suite as the harness does (`suite.run(root, save=False)` by default).
    `resuming`: the visit in flight is answered by a decision, so it goes on rather than being undone. `measured_as`
    is the product measurement this starts on, recorded so it is not started twice on the same one. Changes the
    workspace; every deliberate change is journalled first and put back in a `finally`.
    """
    from app.acceptance import mutation, suite

    root = Path(repo_root)
    mutation.restore_an_interrupted_probe(root)
    record = _record(root)
    if record.get("status") == "done":
        return record
    # Each run with a change rewrites the runner's report: the one of the product as it is is handed back, unless the
    # suite itself changed (then the next measurement writes the new suite's).
    report = suite._the_report(root)  # noqa: SLF001
    report_bytes = report.read_bytes() if report is not None and report.is_file() else None
    version = suite._state(root).get("lock_version")  # noqa: SLF001
    try:
        record = _strengthen(root, record, brief=brief, contract=contract, ask=ask, run=run, rounds=rounds,
                             changes=changes, most_seconds=most_seconds, most_minutes=most_minutes,
                             resuming=resuming, measured_as=measured_as)
    finally:
        if report_bytes is not None and suite._state(root).get("lock_version") == version:  # noqa: SLF001
            report.write_bytes(report_bytes)
    return record


def _strengthen(root: Path, record: dict[str, Any], *, brief: str, contract: Sequence[str], ask: Ask,
                run: Callable[[], Any] | None, rounds: int, changes: int, most_seconds: float, most_minutes: float,
                resuming: bool, measured_as: str) -> dict[str, Any]:
    from app.acceptance import suite
    from app.stacks import contract as stack_contract

    if record.get("visiting") and not resuming:
        # Cut off mid-visit (a deploy, a crash): the suite as it was locked, and that round from its start.
        _lock_again_as(root, record.get("locked") or {})
        record.pop("visiting", None)
        _save(root, record)
    found = stack_contract.the_pack(root)
    # A suite a pack does not cover runs by its own declaration (`suite._command`); its product is where the suite says.
    where = str(found[1].get("project") or "") if found else str((suite.location(root) or ("",))[0])
    project = root / where
    kept_files = set(found[0].kept_files) if found else set()
    kind = found[0].kind if found else "declared"
    run = run or (lambda: suite.run(root, save=False))
    started = time.monotonic()
    if record.get("status") != "strengthening":
        from app.acceptance import by_sprint

        record = {"tried_for": measured_as}
        _save(root, record)
        if not suite.is_locked(root) or by_sprint.addition(root) is not None:
            record["skipped"] = "the suite is not locked in full"
            _save(root, record)
            return record
        baseline = run()
        seconds = time.monotonic() - started
        record["seconds_a_run"] = round(seconds, 1)
        if not passes_in_full(baseline):
            record.update(seconds=round(seconds, 1), skipped="the locked suite does not pass in full on the product")
            _save(root, record)
            return record
        if seconds > most_seconds:
            record.update(status="done", seconds=round(seconds, 1), kind=kind,
                          skipped=f"a run of the suite took {seconds:.0f} s, more than the {most_seconds:.0f} s a "
                                  "strengthening allows")
            return _finish(root, record)
        held = _passing(baseline)
        record.update(held=sorted(held), named=sorted({str(getattr(t, "name", "")) for t in _tests(baseline)}),
                      locked=dict(suite._state(root).get("lock") or {}), kind=kind)  # noqa: SLF001
        ctx = _Context(root, project, run,
                       max(LEAST_SECONDS_FOR_A_CHANGE, int(seconds * CHANGE_RUN_FACTOR) + 30), started, most_minutes)
        measured = _probe(ctx, held, kept_files, changes)
        conclusive = [m for m in measured if not m["everything_failed"]]
        survivors = [m for m in conclusive if not m["noticed"]]
        record.update(
            status="strengthening", changes_tried=len(measured), conclusive=len(conclusive),
            unnoticed_before=len(survivors),
            score_before=round(1 - len(survivors) / len(conclusive), 3) if conclusive else None,
            survivors=[{k: m[k] for k in ("file", "line", "column", "original", "replacement", "text")}
                       for m in survivors[:MOST_SURVIVORS]],
            tried=[_site_key(m) for m in measured], killed=[], rounds=[], round=0,
            seconds=round(time.monotonic() - started, 1),
        )
        started = time.monotonic()
        _save(root, record)
    ctx = _Context(root, project, run,
                   max(LEAST_SECONDS_FOR_A_CHANGE, int(float(record.get("seconds_a_run") or 0) * CHANGE_RUN_FACTOR) + 30),
                   started, most_minutes)
    quotable = sources(brief, contract)
    criteria = [f"{c.id}: {c.text}" for c in suite.criteria(root)]
    for round_ in range(int(record.get("round") or 0) + 1, rounds + 1):
        survivors = list(record.get("survivors") or [])
        if not survivors or ctx.out_of_time(record):
            break
        _unlock(root)
        record["visiting"] = round_
        _save(root, record)
        from app.acceptance.mutation import source_files

        def product_files() -> list[Path]:
            return source_files(project, kept_files)

        before = {p.relative_to(root).as_posix(): p.read_bytes() for p in product_files()}
        locked = dict(record.get("locked") or {})
        last = (record.get("rounds") or [{}])[-1]
        ask(request_text(round_, survivors[:MOST_ASKED_PER_ROUND], brief=brief, contract=list(contract),
                         criteria=criteria, suite_files=sorted(locked), refused_before=last.get("said") or ()),
            round_)
        put_back = _put_back_what_may_not_change(root, locked, before, product_files)
        outcome = _a_round(ctx, record, round_, quotable)
        for reason, count in put_back.items():
            if count:
                outcome["refused"][reason] = outcome["refused"].get(reason, 0) + count
        if outcome["kept"]:
            record["locked"] = suite.lock(root)
            record["lock_version"] = int(suite._state(root).get("lock_version") or 0)  # noqa: SLF001
        else:
            _lock_again_as(root, locked)
        record.pop("visiting", None)
        record["rounds"] = [*(record.get("rounds") or []), outcome]
        record["round"] = round_
        _save(root, record)
        logger.info("Suite strengthening round %d: %d test(s) offered, %d kept, refused %s", round_, outcome["offered"],
                    outcome["kept"], outcome["refused"] or "none")
        if not outcome["offered"]:
            break
    record["seconds"] = round(float(record.get("seconds") or 0) + time.monotonic() - started, 1)
    return _finish(root, record)


def _finish(root: Path, record: dict[str, Any]) -> dict[str, Any]:
    """The step's totals, kept and recorded once; the suite left locked."""
    rounds = list(record.get("rounds") or [])
    refused: dict[str, int] = {}
    for one in rounds:
        for reason, count in (one.get("refused") or {}).items():
            refused[reason] = refused.get(reason, 0) + int(count)
    conclusive = int(record.get("conclusive") or 0)
    unnoticed_after = int(record.get("unnoticed_before") or 0) - len(record.get("killed") or [])
    record.update(
        status="done",
        offered=sum(int(one.get("offered") or 0) for one in rounds),
        kept=sum(int(one.get("kept") or 0) for one in rounds),
        refused=refused,
        score_after=round(1 - unnoticed_after / conclusive, 3) if conclusive else record.get("score_before"),
    )
    record.pop("visiting", None)
    _save(root, record)
    _recorded(record)
    return record


def summary(record: dict[str, Any]) -> dict[str, Any]:
    """What the transcript keeps of a run's step."""
    keys = ("skipped", "kind", "seconds_a_run", "changes_tried", "conclusive", "unnoticed_before", "score_before",
            "score_after", "offered", "kept", "refused", "lock_version", "seconds")
    return {key: record[key] for key in keys if key in record} | {"rounds": len(record.get("rounds") or [])}


def _recorded(record: dict[str, Any]) -> None:
    try:
        from app.observability.transcript import _run_id_from_config, record as write

        fields = summary(record)
        # The product's kind under a name of its own: as `kind` it collided with the record's kind, the write raised,
        # and every strengthening went unrecorded, read as the switch never firing.
        fields["product_kind"] = fields.pop("kind", "")
        # Its firing signal only when it changed the suite: a step that kept no test reached the suite, nothing more.
        said = SAID if record.get("kept") else "The locked suite was checked before its last lock; no test was added"
        write(_run_id_from_config(), "strengthen_locked_suite", RECORD_KIND, message=said, **fields)
    except Exception:  # noqa: BLE001 - the step stands unrecorded
        logger.debug("Could not record the suite's strengthening", exc_info=True)


def effects_lines(records: Iterable[Any]) -> list[str]:
    """`loop.sh effects` (LF.2347): the locked suite strengthened before its last lock - offered, kept, refused, score."""
    rows = [r for r in records or () if isinstance(r, dict) and r.get("kind") == RECORD_KIND]
    head = "LF.2347 locked suite strengthened before its last lock"
    if not rows:
        return [f"     -  {head}: not reached"]
    lines = []
    for row in rows:
        if row.get("skipped"):
            lines.append(f"     1  {head}: skipped ({row['skipped']})")
            continue
        lines.append(f"     1  {head}: {row.get('offered', 0)} offered, {row.get('kept', 0)} kept, refused "
                     f"{row.get('refused') or {}}; score {row.get('score_before')} -> {row.get('score_after')} over "
                     f"{row.get('conclusive')} conclusive of {row.get('changes_tried')} tried")
    return lines


__all__ = [
    "BROKE_A_LOCKED_TEST", "CHANGED_A_LOCKED_FILE", "CHANGED_THE_PRODUCT", "COULD_NOT_BE_CUT", "FAILS_ON_THE_PRODUCT",
    "KEY", "MOST_ROUNDS", "NAME", "NEVER_RAN", "NOTICES_NO_CHANGE", "ON_BY_DEFAULT", "QUOTES_NOTHING", "RECORD_KIND",
    "SAID", "StillVisiting", "effects_lines", "enabled", "explanation", "in_flight", "is_done", "passes_in_full",
    "put_back_the_lock", "quoted",
    "request_text", "sources", "strengthen", "summary", "tests_added", "tried_for",
]


declare_switch("LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK", "Acceptance criteria", signal=SAID, record=RECORD_KIND,
               review_by="2027-01-31")
