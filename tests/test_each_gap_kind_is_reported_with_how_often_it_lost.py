"""Each completion-gap kind is printed with how often it preceded a lost hidden test (harness review HR2.G.3), and
`loop.sh audit` reports, as a standing figure, each kind of blocking gap with how often a run it blocked really lost
a hidden test or an edge (LF.2042).

The external review verification of 2026-12-04 built the table by hand over 212 scored runs: a harness probe's defect
blocked 17 and 10 lost something; the stranger replay's failing CI test command blocked 7 and 1 lost, below the 20%
base rate, and was 6 of the last 8 false alarms. Nothing tracked it, so a kind that stops predicting went unseen. The
gaps are split by the verdict as it is now, an escalation's prefix is the same kind, the stranger replay's failing
step tells its kinds apart, and an edge lost counts as a loss.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
from pathlib import Path

PROBE = "At release a harness probe still finds"
CI = "At release the stranger replay fails: the CI file's test command fails as written"
#: A stranger replay step that blocks (the README start line failing as written is a known defect since LF.2203).
README = "At release the stranger replay fails: the product's install fails on a fresh checkout of what ships"
#: (hidden failed, edges passed of 6, gaps), oldest first; a scored run each.
RUNS = [
    (1, 6, [f"{PROBE}: Requests at the edges of the interface answer 500 on an empty body",
            "3 line(s) of the interface contract were not checked at release: AC-4 command one"]),
    (0, 6, [f"{PROBE}: The server fails on a request with no body"]),
    (0, 5, [f"An escalation left this open (DR-4): {PROBE}: Writes made at the same moment are lost"]),
    (0, 6, [f"{CI}: `npm test` exited 1: FAILED tests/test_auth.py::TestSignup::test_signup"]),
    (0, 6, [f"{CI}: `mvn -q -B test` exited 1: [ERROR] NoteTest.createRejectsNull"]),
    (2, 6, [f"{README}: `npm ci` exited 1: npm error ERESOLVE could not resolve"]),
    (0, 6, []),
    (0, 6, ["Assumed at intake where the brief does not say: one file at a time -> as the brief states it"]),
]


def _module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "loop" / "gap_precision.py"
    spec = importlib.util.spec_from_file_location("loop_gap_precision_blocking", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _bench(tmp_path: Path) -> Path:
    """A stored bench directory: the runs above, scored in order, and one run marked unscored."""
    for n, (failed, edges, gaps) in enumerate(RUNS):
        path = tmp_path / f"run-{n:02d}.json"
        path.write_text(json.dumps({"score": (8 - failed) / 8, "passed": 8 - failed, "failed": failed, "total": 8,
                                    "quality_passed": edges, "quality_total": 6, "completion_gaps": gaps}))
        os.utime(path, (1_000_000 + n, 1_000_000 + n))
    unscored = tmp_path / "run-99.json"
    unscored.write_text(json.dumps({"score": 0.0, "unscored": True, "completion_gaps": [f"{PROBE}: anything"]}))
    os.utime(unscored, (2_000_000, 2_000_000))
    return tmp_path


def _rows(lines: list[str]) -> dict[str, tuple[str, str]]:
    """{kind: (all runs as lost/runs, latest as lost/runs)} from the report's lines."""
    rows = {}
    for line in lines[1:]:
        found = re.match(r"\s*(\d+/\d+)\s+\d+%\s+latest (\d+/\d+)\s+(.+?)(?:\s+\(too few to say\))?$", line)
        rows[found.group(3)] = (found.group(1), found.group(2))
    return rows


def test_a_stored_bench_set_gives_each_blocking_kind_with_the_runs_that_lost(tmp_path):
    gaps = _module()

    lines = gaps.blocking_lines(gaps.scored_results(_bench(tmp_path)), recent=4)

    assert "all 8 scored runs lost one in 38%; the latest 4 in 25%" in lines[0]
    assert _rows(lines) == {PROBE: ("2/3", "0/0"), CI: ("0/2", "0/1"), README: ("1/1", "1/1")}


def test_the_audit_command_prints_it_from_a_bench_directory(tmp_path, capsys):
    gaps = _module()

    gaps.main(["gap_precision.py", "--blocking", str(_bench(tmp_path))])

    printed = capsys.readouterr().out
    assert printed.startswith("blocking gaps:") and f"latest 2/3  {PROBE}" in printed


def test_a_fixture_bench_directory_yields_the_table(tmp_path) -> None:
    gaps = _module()
    for n, (score, carried) in enumerate([
        (1.0, ["3 line(s) of the interface contract were not checked at release"]),
        (0.5, ["7 line(s) of the interface contract were not checked at release", "At release the product does not start"]),
        (0.8, ["2 line(s) of the interface contract were not checked at release"]),
        (1.0, []),
    ]):
        (tmp_path / f"run-{n}.json").write_text(json.dumps({"score": score, "completion_gaps": carried}))

    precision, base, runs = gaps.table(tmp_path)

    assert runs == 4 and base == 0.5
    assert precision["N line(s) of the interface contract"] == (2, 3)
    assert precision["At release the product does not"] == (1, 1)
    lines = gaps.lines_for(["9 line(s) of the interface contract were not checked", "At release the product does not start"],
                           precision, base)
    assert lines[0] == "gap kinds (runs that lost a hidden test: 50% of all scored runs):"
    assert lines[1].endswith("preceded a lost hidden test in 2 of 3 runs (67%)")
    assert lines[2].endswith("too few runs to say (1)")
