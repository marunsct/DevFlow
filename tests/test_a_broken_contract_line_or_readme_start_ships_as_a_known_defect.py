"""A contract line not kept, or a README start line that does not start the product as written, is a known defect.

Replayed on every stored scored run (the gate replay, 2026-12-13): where the interface contract not kept was the only
gap that blocked, 21% of those runs lost a hidden or quality test (9% since December) against a base rate of 17%; the
stranger replay's README start line failing as written, 21%. The harness probe that still finds a defect lost 65%. The
two blocked about twice as many runs that lost nothing as runs that lost something, so they are named to the reader and
the product reads "delivered with known defects". A gap that says the product itself fails - its install on a fresh
checkout, the product the README started answering with a server error, its CI file's tests, a probe - still blocks.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from app import completion_verdict as cv
from app import delivery_notes

CONTRACT = "At release the product does not keep its interface contract: contract 4: AC-3 GET /notes/:id -> 404"
README_NOT_READ = [
    "At release the stranger replay fails: the README start line fails as written: `sh start.sh` (only `PORT` set) - "
    "the service exited with code 1 before answering. It printed: DATA_DIR is not set",
    "At release the stranger replay fails: the README start line fails as written: `cd notes-api && ./start.sh` "
    "(only `PORT` set, on a fresh checkout of what ships, installed by its own install commands) - the service exited "
    "with code 2 before answering. It printed: sh: 1: cd: can't cd to notes-api",
    "At release the stranger replay fails: the README start line fails as written: `npx serve . --listen 3000` (only "
    "`PORT` set) - `GET /` got no answer in 15 seconds. It printed: Accepting connections at http://localhost:3000",
    "At release the stranger replay fails: the README names no line that starts the product, so a stranger cannot "
    "start it.",
    "At release the stranger replay fails: the README names no line that starts the product, so a stranger cannot "
    "start it (it has no README).",
]
STILL_BLOCKING = [
    "At release the stranger replay fails: the product's install fails on a fresh checkout of what ships: `npm ci` "
    "exited 1: npm error ERESOLVE could not resolve",
    "At release the stranger replay fails: the README start line fails as written: `sh start.sh` (only `PORT` set, on "
    "a fresh checkout of what ships, installed by its own install commands) - `GET /health` answered 500. It printed: "
    "Traceback (most recent call last)",
    "At release the stranger replay fails: the CI file's test command fails as written: `npm test` exited 1: 2 failed",
    "At release a harness probe still finds: A request with a malformed body is answered 500: POST /notes",
]


@pytest.mark.parametrize("gap", [CONTRACT, *README_NOT_READ])
def test_a_run_whose_only_gap_is_one_of_these_is_delivered_with_known_defects(gap):
    assert cv.verdict([gap]) == "delivered_with_known_defects"


@pytest.mark.parametrize("gap", STILL_BLOCKING)
def test_a_gap_that_says_the_product_itself_fails_still_makes_it_not_deliverable(gap):
    assert cv.verdict([gap, CONTRACT]) == "not_deliverable"


def test_beside_a_gap_that_blocks_the_contract_line_is_still_listed_for_the_reader():
    probe = STILL_BLOCKING[-1]

    blocking, notes = cv.split([CONTRACT, probe, README_NOT_READ[0]])

    assert blocking == [probe]
    assert notes == [CONTRACT, README_NOT_READ[0]]


def test_the_delivery_notes_name_them_among_the_open_risks():
    shown = delivery_notes.sections([CONTRACT, README_NOT_READ[0]])

    assert CONTRACT in shown["open_risks"] and README_NOT_READ[0] in shown["open_risks"]
    assert shown["informational"] == []


def _gate_replay():
    path = Path(__file__).resolve().parents[1] / "scripts" / "loop" / "gate_replay.py"
    spec = importlib.util.spec_from_file_location("loop_gate_replay_for_known_defects", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_gate_replay_reads_a_stored_run_blocked_on_them_as_delivered_with_known_defects(tmp_path, capsys):
    gaps = [CONTRACT, README_NOT_READ[0]]
    stored = {"score": 1.0, "failed": 0, "quality_passed": 6, "quality_total": 6, "verdict": "not_deliverable",
              "completion_gaps": gaps, "harness": {"status": "completed", "completion_gaps": gaps}}
    (tmp_path / "run-a.json").write_text(json.dumps(stored), encoding="utf-8")

    _gate_replay().main(["--from-dir", str(tmp_path), "--by", "blocking"])

    changed = [line.split()[:3] for line in capsys.readouterr().out.splitlines() if "changed" in line]
    assert changed == [["not_deliverable", "->", "delivered_with_known_defects"]]
