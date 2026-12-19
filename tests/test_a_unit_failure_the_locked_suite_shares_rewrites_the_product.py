"""Where the locked suite fails a criterion along with a unit test, the rewrite takes the product's files, not tests.

Measured: a work order made a service save before it stored the new record. Its own restart test and two criteria
failed, the harness merged them into one defect led by "the unit tests fail", and every rewrite was of a test file,
which no change to could make the criteria pass.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.graph import best_attempt
from app.graph.engineering import SAME_PROBLEM_ELSEWHERE
from app.graph.rewritten_fixes import files_to_fix

FAILURE = "notes survive a restart (shop/tests/test_store.py): 1 != 2"
SAID = f"The unit tests fail. It says:\n- {FAILURE}"
CRITERION = f"{SAME_PROBLEM_ELSEWHERE}- [acceptance suite] [AC-6] Notes survive a restart - this does not work yet."


def _write(root, name, text):
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(text)


@pytest.fixture
def broken_since_the_best(tmp_path, monkeypatch):
    """A product whose best attempt passed 13, and whose store and README changed since."""
    monkeypatch.setenv("KEEP_THE_BEST_ATTEMPT", "1")
    _write(tmp_path, "shop/store.py", "def save():\n    pass\n")
    _write(tmp_path, "shop/routes.py", "def add():\n    pass\n")
    _write(tmp_path, "shop/README.md", "a shop\n")
    _write(tmp_path, "shop/tests/test_store.py", "def test_restart():\n    pass\n")
    _write(tmp_path, ".harness/acceptance-result.json", json.dumps({"ran": True, "passed": 13, "failed": 0}))
    best_attempt.note(tmp_path)
    _write(tmp_path, "shop/store.py", "def save():\n    write()\n    append()\n")
    _write(tmp_path, "shop/README.md", "a shop\nwith more words\n")
    return tmp_path


def _fix(root, description):
    defect = SimpleNamespace(description=description, affected_files=["shop/tests/test_store.py"], actual_behavior="")
    return files_to_fix(defect, FAILURE, root, lambda path: True)


def test_the_product_file_changed_since_the_best_attempt_is_rewritten_and_no_test(broken_since_the_best):
    assert _fix(broken_since_the_best, SAID + CRITERION) == ["shop/store.py"]


def test_a_unit_failure_no_criterion_shares_may_still_rewrite_its_test(broken_since_the_best):
    assert _fix(broken_since_the_best, SAID) == ["shop/tests/test_store.py"]
