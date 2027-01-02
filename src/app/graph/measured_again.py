"""A finding that rests on a command that failed on an earlier product is settled by running that command again (LF.2614).

Measured on a fully right product: its type check failed, a fix repaired the configuration, and nobody ran the check
again. The milestone review read the old failure as the present state, and the release printed "the type check fails"
as a known defect; run on what shipped, the command passes. The product was the one the finding was read on, so holding
the finding to its product (`app.graph.said_earlier`) did not help: it was the evidence that was older.

The command ledger names the product each command ran on (`sandbox._record_execution`). A command a finding says fails,
whose last run was on an earlier product, is run once more on the product as it is:

- at the milestone review, for a gating finding, before it costs the sprint a round of fixes (`measure`);
- at release, for a finding still open, which also covers a product changed after the review (`read`). It still fails:
  the finding stands as a current one. It passes: the finding is printed as said earlier and answered. It could not be
  run: the finding is printed as said earlier and not checked again.

Only a command the run's own ledger holds, with its own arguments, folder and role, through the sandbox and its rules;
at most `MOST_RUNS` for one version of the product, each held to `SECONDS`. Never one that starts a server, installs,
needs the network, carries code on its command line or is meant to change files; what one changes in the product all the
same is put back, and its result is not used. **Anything unknown leaves the finding as it is.**
"""
from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from app.completion_verdict import ANSWERED_BY_A_RUN, SAID_EARLIER
from app.observability.degraded import degraded

logger = logging.getLogger(__name__)

MOST_RUNS = 3
SECONDS = 90
#: A command whose last run took longer is not run again here.
LONGEST_LAST_RUN = 60
#: The product's files are held in memory while a command runs; a larger product runs none.
MOST_HELD_BYTES = 32_000_000

FAILS, PASSES, NOT_CHECKED = "fails", "passes", "not checked"

_A_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")
_FAILS = (r"(?:\bfail(?:s|ed)?\b(?!\s+to\s+(?!compile|run|pass|start|build))|\b(?:is|are|keeps?|still) failing\b|\bbroken\b"
          r"|\bexit(?:s|ed)?\s+(?:with\s+)?(?:code\s+|status\s+)?[1-9]\d*\b|\b(?:does|do|did) not (?:run|pass|compile|build)\b"
          r"|\bcannot (?:be )?run\b|\b(?:reports?|gives?|prints?|shows?|has)\s+(?:[\w-]+\s+){0,2}errors?\b)")
_SAYS_IT_FAILS = re.compile(_FAILS, re.I)
#: A finding that opens on a check failing rests on it; one that opens on the product's behaviour does not.
_A_CHECK_FAILS = re.compile(
    r"\b(?:type[- ]?check\w*|checks?|lint\w*|build|compil\w+|tests?|suites?|commands?|scripts?)\b[^.;:]{0,60}?" + _FAILS, re.I)
#: A failure only under a condition this run would not meet: its passing here answers nothing.
_ONLY_SOMETIMES = re.compile(
    r"\b(?:intermittent\w*|flak\w+|sometimes|occasional\w*|race|fresh|clean|if|when|whenever|unless|without|until)\b", re.I)
#: What a review filter or a record puts before the reviewer's own words.
_PUT_BEFORE = re.compile(
    r"^.*?(?:does not hold as written|recorded as a risk|left this open(?: \(DR-\d+\))?): |^\[\w+\] [\w -]{1,30}: ", re.S)

_CHECKS = frozenset({"test", "build", "default"})
_CHANGES_THINGS = frozenset({"rm", "mv", "cp", "mkdir", "touch", "chmod", "ln", "tee", "sed", "git", "kill", "curl", "wget"})
#: Words of a command that serves, changes files or reaches out, however its runner spells it (`start`, `db:seed`).
_NOT_A_CHECK = re.compile(
    r"^(?:start|serve\w*|dev|preview|watch|e2e|browser|link|publish|audit|add|remove|uninstall|update|upgrade|init|create"
    r"|migrate|seed|deploy|clean|reset|drop|fix|write|format|fmt|u|c|e|eval|in-place)$", re.I)
_A_FILE = re.compile(r"^[\w./@-]+\.[A-Za-z]\w{0,9}$")


@dataclass(frozen=True)
class Reading:
    """What a finding's command says of the product as it is now, and the product its earlier failure was of."""

    state: str
    command: str
    product: str


def _opening(text: str) -> tuple[str, list[str]]:
    words = _PUT_BEFORE.sub("", str(text or "").strip(), count=1)
    sentences = [s for s in _A_SENTENCE_END.split(words) if s.strip()]
    return (sentences[0] if sentences else ""), sentences


def _names(command: str, text: str) -> bool:
    """Whether `text` names this whole command: not the start of a longer word, nor of the same with more options."""
    return re.search(rf"(?<![\w:./-]){re.escape(command)}(?![\w:/-]|\s+--?\w|\s+--\s+-)", text) is not None


def said_to_fail(text: str, commands: Iterable[str]) -> list[str]:
    """The `commands` named in a sentence of the finding that says something fails, always and not under a condition."""
    said = [s for s in _opening(text)[1] if _SAYS_IT_FAILS.search(s) and not _ONLY_SOMETIMES.search(s)]
    return [command for command in commands if any(_names(command, sentence) for sentence in said)]


def rests_on(text: str, commands: Iterable[str]) -> list[str]:
    """The `commands` whose failing is what the finding is about: it opens on a check that fails; [] otherwise."""
    opening, _ = _opening(text)
    if _ONLY_SOMETIMES.search(opening):
        return []
    named = said_to_fail(text, commands)
    clause = opening.split(";")[0]
    for command in named:
        clause = clause.replace(command, "command")
    return named if _A_CHECK_FAILS.search(clause) else []


def _ledger(root: str) -> dict[str, list[dict[str, Any]]]:
    """Each command of two words or more run on the product itself, with its runs, oldest first."""
    from app.acceptance.suite import is_an_acceptance_run
    from app.tools.sandbox import held_to_its_time_limit, read_execution_ledger

    runs: dict[str, list[dict[str, Any]]] = {}
    for entry in read_execution_ledger(root, limit=10_000):
        argv = [str(part) for part in entry.get("command") or []]
        if (len(argv) >= 2 and not str(entry.get("working_directory") or "").startswith(".harness")
                and (entry.get("returncode") is not None or held_to_its_time_limit(entry) or entry.get("measured_again"))
                and not is_an_acceptance_run(root, entry)):
            runs.setdefault(" ".join(argv), []).append(entry)
    return runs


def _failed(entry: dict[str, Any]) -> bool:
    return entry.get("returncode") not in (0, None)


def _last_in_each_folder(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The last run that answered, in each folder the command ran in."""
    return list({entry.get("working_directory"): entry for entry in runs if entry.get("returncode") is not None}.values())


def _may_run(root: str, entry: dict[str, Any]) -> bool:
    """Whether this recorded command only checks the product, as far as its words, its record and the sandbox's rules say."""
    from app.tools.sandbox import CommandNotAllowed, _fetches_dependencies, validate_command

    argv = [str(part) for part in entry["command"]]
    where = Path(root) / str(entry.get("working_directory") or ".")
    words = [word for part in argv[1:] for word in re.split(r"[:=]", part.lstrip("-")) if word]
    if (entry.get("category") not in _CHECKS or not where.is_dir()
            or not isinstance(entry.get("duration_seconds"), (int, float)) or entry["duration_seconds"] > LONGEST_LAST_RUN
            or os.path.basename(argv[0]) in _CHANGES_THINGS or _fetches_dependencies(argv)
            or any(_NOT_A_CHECK.match(word) or "tmp-inline-" in word for word in words)):
        return False
    # A file it names that is gone: it would fail for that, and say nothing of the product.
    if any(_A_FILE.match(part) and "/" in part and not (where / part).exists() for part in argv[1:]):
        return False
    try:
        validate_command(argv, str(entry.get("role") or "general"), root)
    except CommandNotAllowed:
        return False
    return True


def _hold(root: Path, names: Iterable[str]) -> dict[str, tuple[bytes, int]] | None:
    """The product's files with their modes; None when they are too many to hold."""
    held: dict[str, tuple[bytes, int]] = {}
    total = 0
    for name in names:
        path = root / name
        if path.is_symlink() or not path.is_file():
            continue
        total += path.stat().st_size
        if total > MOST_HELD_BYTES:
            return None
        held[name] = (path.read_bytes(), path.stat().st_mode)
    return held


def _put_back(root: Path, held: dict[str, tuple[bytes, int]], listed: set[str]) -> None:
    from app.acceptance.unstable import the_files

    for name, (data, mode) in held.items():
        path = root / name
        if not path.is_file() or path.read_bytes() != data:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(mode)
    for name in set(the_files(root) or {}) - listed:
        (root / name).unlink(missing_ok=True)


def _run_again(root: str, entry: dict[str, Any]) -> None:
    from app.acceptance.unstable import the_files
    from app.tools.sandbox import SandboxExecutor, measuring_again

    # One listing for both: with none, every file of the product would look written by the command, and be removed.
    files = the_files(root)
    held = _hold(Path(root), files) if files else None
    if not files or held is None:
        return
    listed = set(files)
    argv, where = [str(part) for part in entry["command"]], str(entry.get("working_directory") or ".")
    logger.info("Running `%s` once more: a finding rests on a run of an earlier product", " ".join(argv)[:200])
    try:
        with measuring_again(SECONDS):
            SandboxExecutor.execute(argv, repo_root=root, role_name=str(entry.get("role") or "general"),
                                    category=str(entry["category"]), working_directory=None if where == "." else where,
                                    for_the_harness=True)
    finally:
        _put_back(Path(root), held, listed)


def _run_the_old_ones(root: str, commands: list[str], runs: dict[str, list[dict[str, Any]]], product: str) -> bool:
    """Run each of `commands` whose last run was on an earlier product, within the bounds; whether any ran."""
    from app.tools.sandbox import ran_on_an_earlier_product

    tried = [entry for entries in runs.values() for entry in entries
             if entry.get("measured_again") and entry.get("product") == product]
    ran = 0
    for command in commands:
        for entry in _last_in_each_folder(runs[command]):
            if (ran_on_an_earlier_product(entry, product) and len(tried) + ran < MOST_RUNS
                    and not any(t["command"] == entry["command"]
                                and t.get("working_directory") == entry.get("working_directory") for t in tried)
                    and _may_run(root, entry)):
                _run_again(root, entry)
                ran += 1
    return bool(ran)


def measure(root: str | Path, findings: Iterable[str]) -> None:
    """Run again each command a finding says fails whose last run was on an earlier product. Never raises."""
    try:
        from app.acceptance.unstable import code_fingerprint

        root, product = str(root), code_fingerprint(root)
        if not product:
            return
        for finding in findings:
            runs = _ledger(root)
            _run_the_old_ones(root, said_to_fail(finding, runs), runs, product)
    except Exception as error:  # noqa: BLE001 - the finding stands as it was raised
        degraded("measured_again.measure", error)


def read(root: str | Path, finding: str) -> Reading | None:
    """What the command a finding rests on says of the product as it is now, run again when its last run is older; None
    when the finding rests on no recorded failure, or nothing can be told. Never raises."""
    try:
        from app.acceptance.unstable import code_fingerprint
        from app.agents.data_loss_findings import says_stored_data_is_destroyed
        from app.graph.workflow import _ran_no_test_that_passed
        from app.tools.sandbox import ran_on_an_earlier_product

        root = str(root)
        runs = _ledger(root)
        commands = [c for c in rests_on(finding, runs) if any(_failed(entry) for entry in runs[c])]
        if not commands or says_stored_data_is_destroyed(finding):
            return None
        product = code_fingerprint(root)
        if not product:
            return None
        if _run_the_old_ones(root, commands, runs, product):
            runs = _ledger(root)
        last = [(c, entry) for c in commands for entry in _last_in_each_folder(runs[c])]
        if any(not entry.get("product") for _, entry in last):
            return None
        old = [(c, entry) for c, entry in last if ran_on_an_earlier_product(entry, product)]
        now = [(c, entry) for c, entry in last if entry["product"] == product]

        def reading(state: str, command: str) -> Reading:
            failed = next((str(e.get("product") or "") for e in reversed(runs[command]) if _failed(e)), "")
            return Reading(state, command, failed)

        for command, entry in now:
            if _failed(entry) or _ran_no_test_that_passed(entry):
                return reading(FAILS, command)
        for command, entry in old:
            if _failed(entry):
                return reading(NOT_CHECKED, command)
        return None if old else reading(PASSES, commands[0])
    except Exception as error:  # noqa: BLE001 - the finding stands as it was raised
        degraded("measured_again.read", error)
        return None


def passes_now(root: str | Path, finding: str) -> str:
    """The command a finding rests on when it passes on the product as it is now; "" otherwise."""
    found = read(root, finding)
    return found.command if found is not None and found.state == PASSES else ""


def told(line: str, found: Reading) -> str:
    """The release line of a finding whose command was read: as it is when the command still fails."""
    of = f"of product {found.product[:8]}; " if found.product else ""
    if found.state == PASSES:
        return f"{ANSWERED_BY_A_RUN} ({of}`{found.command}` failed then and passes on the product as it ships): {line}"
    if found.state == NOT_CHECKED:
        return (f"{SAID_EARLIER} ({of}`{found.command}` failed then, the product has changed since, and it was not run "
                f"again): {line}")
    return line


__all__ = ["FAILS", "NOT_CHECKED", "PASSES", "Reading", "measure", "passes_now", "read", "rests_on", "said_to_fail", "told"]
