"""Most of a suite refused a connection, on a product delivered before the run: nothing in the suite starts it, so it
goes back to its author and is never locked against the product (M2.22)."""
from __future__ import annotations

import re

import pytest

from app.acceptance import junit, suite
from app.acceptance.regression_contract import mark_seeded
from workflow_nodes import an_acceptance_review_measured

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
REFUSED = "httpx.ConnectError: [Errno 111] Connection refused"
SPEC = "import httpx\n\ndef test_ac1_lists(base_url):\n    assert httpx.get(base_url + '/notes').status_code == 200\n"
LISTENING_ALREADY = "import pytest\n\n@pytest.fixture\ndef base_url():\n    return 'http://127.0.0.1:8000'\n"
STARTS_IT = "import subprocess\n\nsubprocess.Popen(['sh', 'start.sh'])\n"


def _ran(refused: int, passed: int = 0) -> suite.AcceptanceResult:
    return suite.AcceptanceResult(ran=True, exit_code=1, command="pytest acceptance", report=junit.Report(found=True, tests=[
        *(junit.TestResult(name=f"test_ac1_lists_{n}", outcome="failed", message=REFUSED) for n in range(refused)),
        *(junit.TestResult(name=f"test_ac1_other_{n}") for n in range(passed))]))


def _review(tmp_path, measured, conftest=LISTENING_ALREADY):
    return an_acceptance_review_measured(tmp_path, measured, files={"conftest.py": conftest, "test_notes.py": SPEC})


def _told(update) -> list[str]:
    return [item for item in update.get("acceptance_feedback") or [] if "refused a connection" in item]


@pytest.mark.parametrize("conftest", [LISTENING_ALREADY, STARTS_IT], ids=["none starts it", "two of many start one"])
def test_before_the_lock_it_goes_back_to_the_author_with_how_to_start_it(tmp_path, conftest):
    mark_seeded(tmp_path, {"type": "archive"})

    update = _review(tmp_path, _ran(refused=39, passed=2), conftest)

    assert update["stage"] == "acceptance_author" and not suite.is_locked(tmp_path)
    (told,) = _told(update)
    assert "39 of the suite's 41 tests" in told and "DATA_DIR" in told and "PORT" in told
    assert not BANNED.search(told)


def test_a_few_refused_connections_are_not_the_suite_s_fault(tmp_path):
    mark_seeded(tmp_path, {"type": "archive"})

    assert _told(_review(tmp_path, _ran(refused=2, passed=5))) == []


def test_a_product_being_built_from_nothing_is_not_judged_by_it(tmp_path):
    assert _told(_review(tmp_path, _ran(refused=39, passed=2))) == []


@pytest.mark.parametrize("conftest, at_fault", [(LISTENING_ALREADY, True), (STARTS_IT, False)],
                         ids=["a suite that starts nothing", "one that starts it, on a product a fix broke"])
def test_once_locked_only_a_suite_that_starts_nothing_is_at_fault(tmp_path, conftest, at_fault):
    mark_seeded(tmp_path, {"type": "archive"})
    folder = tmp_path / "notes" / "acceptance"
    folder.mkdir(parents=True)
    (tmp_path / ".project-directory").write_text("notes\n")
    (folder / "conftest.py").write_text(conftest)
    (folder / "test_notes.py").write_text(SPEC)
    suite.lock(tmp_path)
    result = _ran(refused=25, passed=1)

    found = suite.findings_that_reopen(tmp_path, result, suite.tests_that_cannot_pass(tmp_path, result))

    assert bool([item for item in found if "refused a connection" in item]) is at_fault
