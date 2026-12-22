"""A hidden test the rig could not point at the product is a rig miss, not a loss (combined plan 2026-12-22, item 1).

Measured over 365 runs: 29 lost a hidden test and about 7 of them were the rig not finding the product's shape - a
library scored 0/10 three times with every test failing "rig could not find how to ask whether a shop is open", a
service 0/10 on "no totals per category found: none of [...]", a page 9/10 on "rig could not find a control marking
an entry as every year". Each was recorded as a loss and, under a delivered verdict, as a silent loss, so the weekly
silent-loss count was inflated by about a third. The rigs already say "rig could not ..." so a product the rig cannot
read is never scored as wrong in silence; the scorer now reads that and records `rig_miss`, counted on its own.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _script(name: str, path: Path):
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(path.parent))


score = _script("score", ROOT / "scripts" / "bench" / "score.py")
starts = _script("starts", ROOT / "scripts" / "loop" / "starts.py")

LIBRARY_NOT_FOUND = ("Failed: rig could not find how to ask whether a shop is open: tried [\"is_open_at('Mon-Fri "
                     "09:00-17:30', datetime.datetime(2027, 3, 10, 12, 0))\"]")
ROUTE_NOT_FOUND = ("failed on setup with \"Failed: no totals per category found: none of ['/expenses/totals', "
                   "'/expenses/summary'] gave the probe category its total\"")


def failed(name: str, message: str) -> dict:
    return {"name": name, "outcome": "failed", "message": message}


def passed(name: str) -> dict:
    return {"name": name, "outcome": "passed", "message": ""}


def record(tests: list[dict], verdict: str = "delivered", quality: list[dict] | None = None) -> dict:
    """A scored record as `score.py` writes it, before `verdict_honesty` is added."""
    found = {"benchmark": "some-lib", "passed": sum(t["outcome"] == "passed" for t in tests),
             "total": len(tests), "tests": tests, "unscored": False, "brief_mismatch": False, "verdict": verdict,
             "harness": {"status": "completed", "verdict": verdict}, "notes": []}
    found["score"] = round(found["passed"] / found["total"], 3)
    if quality is not None:
        found["quality_tests"] = quality
        found["quality_total"] = len(quality)
        found["quality_passed"] = sum(t["outcome"] == "passed" for t in quality)
    return found


def test_a_delivered_run_whose_every_failure_is_the_rig_not_finding_the_product_is_no_silent_loss():
    stored = record([failed(f"test_{i}", LIBRARY_NOT_FOUND) for i in range(10)])

    honesty = score.verdict_honesty(stored)

    assert honesty["silent_loss"] is False
    assert honesty["rig_miss"] is True
    assert honesty["hidden_outcome"] == "rig_miss"
    assert honesty["verdict_honesty"].startswith("RIG MISS")


def test_an_older_rig_s_route_not_found_message_is_a_rig_miss_too():
    stored = record([failed(f"test_{i}", ROUTE_NOT_FOUND) for i in range(10)])

    assert score.verdict_honesty(stored)["hidden_outcome"] == "rig_miss"


def test_one_rig_miss_beside_nine_passes_is_a_rig_miss():
    stored = record([*(passed(f"test_{i}") for i in range(9)),
                     failed("test_yearly", "rig could not find a control marking an entry as every year")])

    honesty = score.verdict_honesty(stored)

    assert (honesty["hidden_outcome"], honesty["silent_loss"]) == ("rig_miss", False)


def test_a_real_failure_beside_rig_misses_is_still_a_silent_loss():
    stored = record([failed("test_a", LIBRARY_NOT_FOUND), failed("test_b", "assert 3 == 4")])

    honesty = score.verdict_honesty(stored)

    assert (honesty["hidden_outcome"], honesty["silent_loss"]) == ("loss", True)
    assert "test_b" in honesty["verdict_honesty"]


def test_an_edge_lost_for_real_beside_a_rig_miss_on_one_hidden_test_is_still_a_silent_loss():
    stored = record([passed("test_a"), failed("test_b", LIBRARY_NOT_FOUND)],
                    quality=[failed("edge_empty", "assert '' == 'x'")])

    honesty = score.verdict_honesty(stored)

    assert (honesty["hidden_outcome"], honesty["silent_loss"]) == ("loss", True)


def test_when_the_rig_could_read_no_hidden_test_the_edges_say_nothing_of_the_product():
    """Measured: a library whose package the rig could not import lost all ten hidden tests to "rig could not find",
    and one quality test that never reached the product failed on its empty answer."""
    stored = record([failed(f"test_{i}", LIBRARY_NOT_FOUND) for i in range(10)],
                    quality=[failed("edge_closed_all_week", "AssertionError: assert [] == [None]")])

    assert score.verdict_honesty(stored)["hidden_outcome"] == "rig_miss"


def test_a_plain_assertion_failure_is_a_loss():
    stored = record([passed("test_a"), failed("test_b", "AssertionError: assert 200 == 201")])

    assert score.verdict_honesty(stored)["hidden_outcome"] == "loss"


def test_a_run_with_nothing_lost_passes():
    assert score.verdict_honesty(record([passed("test_a")]))["hidden_outcome"] == "pass"


def test_the_release_rule_names_a_rig_miss_and_not_a_silent_loss():
    stored = {**record([failed(f"test_{i}", LIBRARY_NOT_FOUND) for i in range(10)]), "run": "r1"}

    failures = score.release_failures([stored], floor=0.9)

    assert not any("SILENT LOSS" in line for line in failures)
    assert any("rig miss" in line.lower() for line in failures)


def test_a_rig_miss_is_no_loss_in_the_shared_reading_of_a_run():
    stored = record([failed(f"test_{i}", LIBRARY_NOT_FOUND) for i in range(10)])

    assert starts.rig_miss(stored) is True
    assert starts.lost_something(stored) is False


def test_a_stored_record_written_before_the_field_is_read_from_its_test_messages():
    stored = record([failed(f"test_{i}", LIBRARY_NOT_FOUND) for i in range(10)])
    stored["silent_loss"] = True  # what the old scorer wrote

    assert starts.rig_miss(stored) is True
