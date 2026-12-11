"""The acceptance suite run one file at a time, when the whole of it gives no answer.

A suite that hangs reports nothing: one run's locked suite timed out on its
first run (exit 124, no test reported) and a frontier model spent 38 minutes
running files one by one to find that the product's `start()` resolved before
its socket was bound. The harness can run them one by one itself, each with a
short limit (`sandbox.TIMEOUTS["probe"]`), and say which file does not finish
and what each failing file printed.
"""

from __future__ import annotations

import fnmatch
import logging
from collections import OrderedDict
from pathlib import Path
from typing import Any, Callable, Sequence

logger = logging.getLogger(__name__)

#: Characters of one file's output kept.
MOST_OUTPUT_CHARACTERS = 2_500

Runner = Callable[[Sequence[str], str, str], dict[str, Any]]

#: (workspace, product fingerprint, file) -> that file's run and the report it left. Measured on one web run: sixteen
#: open defects were each re-measured at dispatch, and the eight browser files they shared ran 53 times in 20 minutes
#: on a product nothing had changed, before any fixer was sent. A file asked for again of the same product is judged
#: from its run, by the asking defect's own criteria; any change to the product changes the fingerprint.
_RUNS: "OrderedDict[tuple[str, str, str], tuple[dict[str, Any], dict[Path, bytes]]]" = OrderedDict()
MOST_REMEMBERED_RUNS = 256


def forget_runs() -> None:
    """Every remembered file run dropped."""
    _RUNS.clear()


def _the_product(repo_root: str | Path) -> str:
    """The product's fingerprint, or "" when it has none (then nothing is reused)."""
    try:
        from app.acceptance import unstable

        return str(unstable.fingerprint(repo_root) or "")
    except Exception:  # noqa: BLE001 - a product that cannot be told apart is never reused
        return ""


def _the_command_for(argv: Sequence[str], file: str, directory: str, pattern: str) -> list[str]:
    """The suite's command with its file selection replaced by one file."""
    selects = [
        i for i, arg in enumerate(argv)
        if not str(arg).startswith("-") and (pattern and fnmatch.fnmatch(Path(str(arg)).name, pattern)
                                               or "*" in str(arg) or str(arg).rstrip("/") == directory.rstrip("/"))
    ]
    if not selects:
        return [*argv, file]
    command = [arg for i, arg in enumerate(argv) if i not in selects[1:]]
    command[selects[0]] = file
    return command


def _its_own_tests(report: Path, naming: set[str]) -> str:
    """`finished` when every test in the file's report that carries one of `naming` passed, `failed` when one did not; "" when none carries one.

    A file holds tests of several criteria. Judged by its exit code, a defect
    whose own tests passed stayed open while a sibling test of another
    criterion failed - measured on a gate run: AC-9's six tests passed, the
    file also held a later sprint's AC-8 test, and AC-9 was left open each
    round its fix was measured.
    """
    from app.acceptance import junit

    # By the test's own name: its suite is the file, and a file named for
    # several criteria would give each of its tests every one of them.
    own = [t for t in junit.read(report).tests if set(junit.tags_in(t.name)) & naming]
    if not own:
        return ""
    # Skipped is not passed: measured on one run, a defect whose tests were all
    # written `test.skip(...)` was closed at dispatch as already fixed.
    if not all(t.outcome in ("passed", "skipped") for t in own):
        return "failed"
    return "finished" if any(t.outcome == "passed" for t in own) else "skipped"


def each_file(repo_root: str | Path, record: dict[str, Any], run: Runner, *, naming: set[str] | None = None,
              with_tests: bool = False) -> list[dict[str, Any]]:
    """Each acceptance file's own run: its path, `finished`/`failed`/`hung`, and the end of its output.

    `naming`: only the files whose text names one of these (criterion ids, for one defect's check),
    each judged by its tests that carry one of them (`_its_own_tests`) when its report says.
    `with_tests`: each run also carries `tests` - its report's tests that carry one of `naming`, each with its outcome
    and message, in the file's order - and `server_log`, what the product's server logged in the whole of its output
    (`suite.what_the_server_logged`), for a fixer shown what its tests do now (`app.graph.first_failure`).
    """
    project = str(record.get("project") or "")
    directory = str(record.get("acceptance_dir") or "")
    pattern = str(record.get("acceptance_pattern") or "*")
    argv = list(record.get("acceptance_test") or [])
    base = Path(repo_root) / project / directory
    if not argv or not base.is_dir():
        return []
    # Once a file's run shows the product never came up, the rest would each wait out the same start: measured
    # on one run, five files waited 60 seconds each after every write a fixer made.
    never_started: dict[str, str] = {}
    report = Path(repo_root) / project / str(record.get("acceptance_report") or "") if record.get("acceptance_report") else None
    # The whole suite's report is what the next round reads (MEASURE_ONCE reuses it): one file's run must not leave
    # its own in its place. Measured on one run: a defect's re-measure ran one file, the round then read that
    # file's ten tests as the suite's thirteen, and a green suite was reopened for three tests "never run".
    kept = _the_report_as_it_is(report)
    product = _the_product(repo_root)
    try:
        return _each(repo_root, project, directory, pattern, argv, base, naming, report, never_started, run, product,
                     with_tests)
    finally:
        _put_back(report, kept)


def _worth_remembering(outcome: dict[str, Any], report: Path | None, left: dict[Path, bytes]) -> bool:
    """Whether a file's run says something of the product to judge it again by: it ended by itself and reached a test.

    Measured on a web run: one file's run met its time limit, the server it started lived on holding the product's
    port, and the next run ended at once with no test; both were kept for the product and replayed to each defect
    asked of it, though neither had measured it.
    """
    output = " ".join(str(outcome.get(key) or "") for key in ("stdout", "stderr", "error"))
    if str(outcome.get("returncode", "")) == "124" or "timed out" in output.lower():
        return False
    from app.acceptance import junit, unmeasured

    if report is not None:
        try:
            reached = bool(left) and bool(junit.read(report).tests)
        except Exception:  # noqa: BLE001 - a report that cannot be read reached nothing known
            reached = False
        if not reached:
            return False
    # Read as if it reached none: a file run once more costs a minute, a run that measured nothing replayed costs a fix.
    return not unmeasured.why(outcome)


def _the_report_as_it_is(report: Path | None) -> dict[Path, bytes]:
    """Every file of the suite's report as it is now: the file, or each report in its folder."""
    if report is None:
        return {}
    try:
        files = sorted(report.glob("*.xml")) if report.is_dir() else [report] if report.is_file() else []
        return {path: path.read_bytes() for path in files}
    except OSError:
        return {}


def _put_back(report: Path | None, kept: dict[Path, bytes]) -> None:
    """The suite's report as it was before one file's run replaced it; none, when there was none."""
    if report is None:
        return
    try:
        from app.acceptance import junit

        junit.clear(report)
        for path, content in kept.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    except OSError:
        logger.debug("Could not put the suite's report back", exc_info=True)


def _each(repo_root: str | Path, project: str, directory: str, pattern: str, argv: list[Any], base: Path,
          naming: set[str] | None, report: Path | None, never_started: dict[str, str], run: Runner,
          product: str = "", with_tests: bool = False) -> list[dict[str, Any]]:
    """`each_file`'s runs, one file at a time."""
    found: list[dict[str, str]] = []
    from app.analysis.walk import files_under
    from app.acceptance.suite import the_product_did_not_start

    # Not into `node_modules`: a suite with its own dependencies holds
    # thousands of files there, and a package's own `*.spec.js` is no test of
    # this product.
    for path in sorted(p for p in files_under(base, ("node_modules",)) if fnmatch.fnmatch(p.name, pattern)):
        relative = path.relative_to(Path(repo_root) / project).as_posix()
        if naming is not None:
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if not any(name in text for name in naming):
                continue
        if never_started:
            found.append({"file": f"{project}/{relative}" if project else relative, **never_started})
            continue
        key = (str(Path(repo_root).resolve()), product, relative) if product else None
        remembered = _RUNS.get(key) if key else None
        if remembered is not None:
            outcome, left = remembered
            if report is not None:
                _put_back(report, left)
            logger.info("%s: its run on this same product reused, not run again", relative)
        else:
            if naming is not None and report is not None:
                from app.acceptance import junit

                junit.clear(report)
            outcome = run(_the_command_for(argv, relative, directory, pattern), "probe", project) or {}
            left = _the_report_as_it_is(report)
            if key and _worth_remembering(outcome, report, left):
                _RUNS[key] = (outcome, left)
                while len(_RUNS) > MOST_REMEMBERED_RUNS:
                    _RUNS.popitem(last=False)
        output = (str(outcome.get("stdout") or "") + str(outcome.get("stderr") or "") + str(outcome.get("error") or ""))
        code = str(outcome.get("returncode", ""))
        hung = code == "124" or "timed out" in output.lower()
        verdict = "finished" if code == "0" else "failed"
        if naming is not None and not hung and report is not None:
            verdict = _its_own_tests(report, naming) or verdict
        found.append({
            "file": f"{project}/{relative}" if project else relative,
            "outcome": "hung" if hung else verdict,
            "output": output.strip()[-MOST_OUTPUT_CHARACTERS:],
            **(_its_tests_and_log(report, naming, output) if with_tests else {}),
        })
        if the_product_did_not_start(output):
            never_started = {"outcome": found[-1]["outcome"],
                             "output": f"Not run: the product did not start for {found[-1]['file']}, so it would "
                                       "not start for this file either."}
    return found


def _its_tests_and_log(report: Path | None, naming: set[str] | None, output: str) -> dict[str, Any]:
    """A file run's own tests, as its report has them, and what the server logged in its whole output."""
    from app.acceptance import junit
    from app.acceptance.suite import what_the_server_logged

    tests: list[dict[str, str]] = []
    if report is not None and naming:
        try:
            tests = [{"name": t.name, "outcome": t.outcome, "message": t.message, "file": t.file}
                     for t in junit.read(report).tests if set(junit.tags_in(t.name)) & naming]
        except Exception:  # noqa: BLE001 - a report that cannot be read holds no tests
            tests = []
    return {"tests": tests, "server_log": what_the_server_logged(output)}


def defects_from(runs: list[dict[str, str]], owner: str, limit_seconds: int) -> list[Any]:
    """One defect per acceptance file that hung or failed, owned by the role that writes the product."""
    from app.agents.specialists import ReportedDefect

    defects = []
    for run in runs:
        if run["outcome"] == "finished":
            continue
        hung = run["outcome"] == "hung"
        defects.append(ReportedDefect(
            description=(
                f"`{run['file']}` does not finish within {limit_seconds} s: the product, started for it, "
                "leaves a server, a timer or a connection open, or never becomes ready."
                if hung else f"`{run['file']}` fails. Its output ends:\n{run['output']}"
            ),
            severity="major",
            reproduction_steps=f"Run the acceptance suite on `{run['file']}` alone.",
            expected_behavior="The file's tests run to the end and pass.",
            actual_behavior=run["output"] or ("It was still running when stopped." if hung else "It exits non-zero."),
            affected_files=[],
            owner=owner,
        ))
    return defects
