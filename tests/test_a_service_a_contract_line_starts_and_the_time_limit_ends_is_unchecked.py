"""A contract line that starts the service, ended by the probe's own time limit, is unchecked, not broken (LF.2252).

Measured on a service release that passed every hidden test: the contract line `AC-16 command .venv/bin/python app.py
-> stdout 'GET /workshops 200' exit 0` starts the product's server, which serves until it is stopped and prints that
access-log line only once a request comes. Run at release, the probe's time limit ended it (exit 124), and "it exited
124" was reported as a broken contract, so the product shipped as not deliverable. A server never ends by itself: its
exit code at the time limit says nothing. A refusal line, a command-line product's line and a command that ends by
itself with the wrong code still break the contract.
"""
from __future__ import annotations

import pytest

from app.acceptance import interface_contract
from app.stacks import contract, pack_named

THE_RUN_S_LINE = "AC-16 command .venv/bin/python app.py -> stdout 'GET /workshops 200' exit 0"
#: What the sandbox answers for a command its time limit ended.
ENDED_AT_THE_LIMIT = {
    "error": "Command timed out after 20 seconds; it was ended at the time limit. Its output so far is in stdout and "
             "stderr.",
    "stdout": "",
    "stderr": "",
    "returncode": "124",
}


def _release(tmp_path, line: str, outcome: dict, pack: str | None = None):
    (tmp_path / "product").mkdir(exist_ok=True)
    if pack:
        contract.write(tmp_path, pack_named(pack), "product", "Product")
    checks, unreadable = interface_contract.parse([line])
    assert unreadable == []
    failed: list[str] = []
    unchecked: list[str] = []
    interface_contract._run_each_command(checks, "product", lambda argv, category, where: dict(outcome), failed,
                                         unchecked, root=tmp_path)
    return failed, unchecked


@pytest.mark.parametrize("pack", [None, "python-http-api", "python-cli"])
def test_a_line_waiting_for_a_served_request_s_log_line_is_unchecked_at_the_time_limit(tmp_path, pack):
    failed, unchecked = _release(tmp_path, THE_RUN_S_LINE, ENDED_AT_THE_LIMIT, pack)

    assert failed == [] and len(unchecked) == 1 and "time limit" in unchecked[0]


def test_a_service_s_start_line_with_no_printed_text_is_unchecked_at_the_time_limit(tmp_path):
    failed, unchecked = _release(tmp_path, "AC-2 command .venv/bin/python app.py -> exit 0", ENDED_AT_THE_LIMIT,
                                 "python-http-api")

    assert failed == [] and len(unchecked) == 1 and "time limit" in unchecked[0]


@pytest.mark.parametrize("pack", [None, "python-cli", "python-library"])
def test_a_command_that_never_ends_where_nothing_serves_still_breaks_the_line(tmp_path, pack):
    failed, unchecked = _release(tmp_path, "AC-3 command wordstats sample.txt -> stdout 'words: 9' exit 0",
                                 ENDED_AT_THE_LIMIT, pack)

    assert unchecked == [] and len(failed) == 1 and "it exited 124" in failed[0]


def test_a_service_start_that_ends_by_itself_with_a_failure_still_breaks_the_line(tmp_path):
    outcome = {"stdout": "", "stderr": "PORT is not usable: 8000 (address already in use)\n", "returncode": "1"}

    failed, unchecked = _release(tmp_path, THE_RUN_S_LINE, outcome, "python-http-api")

    assert unchecked == [] and len(failed) == 1 and "it exited 1" in failed[0]


def test_a_service_s_refusal_line_ended_at_the_time_limit_is_not_left_unchecked(tmp_path):
    failed, unchecked = _release(tmp_path, "AC-17 command .venv/bin/python app.py --port none -> exit 1",
                                 ENDED_AT_THE_LIMIT, "python-http-api")

    assert unchecked == []
