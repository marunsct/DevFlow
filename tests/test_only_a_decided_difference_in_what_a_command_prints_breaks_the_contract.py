"""Only a decided difference in what a contract command printed breaks the contract; prose about the output does not.

Measured over two batches: the release's contract probe blocked products that passed every hidden test, each time on a
new shape of line - a library's `pip install -e ".[dev]" -> stdout 'installs the local textkit package editable plus
pytest ...'`, a service's `cd notes-api && npm run test:acceptance -> stdout "Playwright request-fixture results
against the service the harness starts ..."` - where the line's prose was compared character for character with what
the command printed. A line now breaks on its printed text only where the text is a pure literal and differs, or where
a success line promised output and nothing at all was printed; any other difference is unchecked, with its reason.
"""
from __future__ import annotations

import pytest

from app.acceptance import interface_contract

# The two lines as the releases held them, and the start of what each command printed there.
PIP_INSTALL = ("AC-5 command pip install -e \".[dev]\" -> stdout 'installs the local textkit package editable plus "
               "pytest from the dev extra into the project .venv, run from text-toolkit-library/' exit 0")
PIP_PRINTED = ("Obtaining file://text-toolkit-library\n  Installing build dependencies: started\n"
               "  Installing build dependencies: finished\n")
ACCEPTANCE_RUN = ("AC-4 command cd notes-api && npm run test:acceptance -> stdout \"Playwright request-fixture results "
                  "against the service the harness starts through start.sh; the script itself is the harness's and is "
                  "kept as it is\" exit 0")
ACCEPTANCE_PRINTED = ("> notes-api-acceptance@0.1.0 test:acceptance\n> playwright test\n\n\n"
                      "Running 11 tests using 1 worker\n\n  11 passed (2.1s)\n")


def _release(line: str, printed: str, code: int = 0, stderr: str = ""):
    checks, unreadable = interface_contract.parse([line])
    assert unreadable == [], unreadable
    failed: list[str] = []
    unchecked: list[str] = []
    interface_contract._run_each_command(
        checks, "proj", lambda argv, category, where: {"returncode": code, "stdout": printed, "stderr": stderr},
        failed, unchecked)
    return failed, unchecked


@pytest.mark.parametrize("line, printed", [(PIP_INSTALL, PIP_PRINTED), (ACCEPTANCE_RUN, ACCEPTANCE_PRINTED)])
def test_prose_about_the_output_is_unchecked_not_broken(line, printed):
    failed, unchecked = _release(line, printed)

    assert failed == [] and len(unchecked) == 1 and line in unchecked[0]


def test_an_output_of_several_lines_written_out_on_one_line_is_kept():
    # The contract's lines are read with their whitespace runs made one space, so the specification's three lines
    # reach the release as one.
    line = "AC-1 command hours sample.txt -> stdout 'acme 2.5 h\n  birchwood 1.5 h\n  total 4 h' exit 0"

    assert _release(line, "acme 2.5 h\nbirchwood 1.5 h\ntotal 4 h\n") == ([], [])


@pytest.mark.parametrize("line, printed, said", [
    ("AC-1 command hours sample.txt -> stdout 'total 4 h' exit 0", "total 3 h\n", "it printed 'total 3 h'"),
    ("AC-7 command dupes photos --json -> stdout '{\"total_reclaimable_bytes\": 10}' exit 0",
     '{"total_reclaimable_bytes": 0}\n', "total_reclaimable_bytes"),
    ("AC-2 command dupes photos -> stdout 'No duplicate files found in photos.' exit 0", "No duplicates.\n",
     "No duplicates."),
    ("AC-1 command hours sample.txt -> stdout 'acme 2.5 h birchwood 1.5 h total 4 h' exit 0",
     "acme 2.5 h\nbirchwood 1.5 h\ntotal 5 h\n", "total 5 h"),
])
def test_a_pure_literal_the_command_did_not_print_still_breaks_the_line(line, printed, said):
    failed, unchecked = _release(line, printed)

    assert unchecked == [] and len(failed) == 1 and said in failed[0]


@pytest.mark.parametrize("line", [
    "AC-1 command hours sample.txt -> stdout 'total 4 h' exit 0",
    PIP_INSTALL,
])
def test_a_command_that_printed_nothing_at_all_where_output_was_promised_still_breaks_the_line(line):
    failed, unchecked = _release(line, "")

    assert unchecked == [] and len(failed) == 1


def test_a_command_that_exits_non_zero_where_the_line_promises_success_still_breaks_it():
    failed, unchecked = _release(ACCEPTANCE_RUN, ACCEPTANCE_PRINTED, code=1)

    assert unchecked == [] and len(failed) == 1 and "it exited 1" in failed[0]


@pytest.mark.parametrize("text", [
    "total 0 h",
    '{"clients":[{"client":"acme","hours":2.5}],"total":2.5}',
    r"words: 6\nlines: 2\ncharacters: 20\n",
    "invalid time: 24:00",
    "No duplicate files found in photos.",
])
def test_an_output_given_as_itself_is_a_pure_literal(text):
    assert interface_contract.is_a_pure_literal(text)


@pytest.mark.parametrize("text", [
    "installs the local textkit package editable plus pytest from the dev extra into the project .venv",
    "The unit suite passes and writes test-results/unit.xml; no external service is reachable.",
    "the text document for the scanned folder",
    "Contains a listening line",
    r"words: <n>\nlines: <n>",
    "a message naming the hour that is out of range",
])
def test_prose_or_a_shape_is_no_pure_literal(text):
    assert not interface_contract.is_a_pure_literal(text)
