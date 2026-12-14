"""A contract command line whose printed text is described in words is judged on the literal text it quotes, never failed
for not printing the description itself.

Measured on three releases of two command-line families: `--help` and `-h` lines whose printed text was a description
(`'Usage line, description, help entries for file, --top, --json, and an epilog ...'`, `"Usage line and description
containing 'Summarize a CSV file: ...'"`) were reported as a broken interface contract against products that printed
exactly that usage text and passed every hidden test. A described line still fails when the command exits otherwise or
prints nothing at all.
"""
from __future__ import annotations

import pytest

from app.acceptance import interface_contract

# The real lines, each with what its product printed for it at release.
WORDSTATS_HELP = ("AC-6 command python -m wordstats --help -> stdout 'Usage line, description, help entries for file, "
                  "--top, --json, and an epilog with three worked examples.' exit 0")
WORDSTATS_PRINTED = """usage: python -m wordstats [-h] [--top N] [--json] file

Count words, lines and characters of a text file.

positional arguments:
  file        path to the text file, or '-' for standard input

options:
  -h, --help  show this help message and exit
  --top N     print the N most frequent words instead of the counts
  --json      print the result as a JSON object

examples: python -m wordstats report.txt python -m wordstats --top 5
report.txt cat report.txt | python -m wordstats -
"""
CSVSUM_SHORT_HELP = ("command python -m csvsum -h -> stdout \"Usage line and description containing 'Summarize a CSV file: "
                     "row count, empty cells, and per-column stats'.\" exit 0")
CSVSUM_SHORT_PRINTED = """usage: csvsum [-h] [--json] FILE

Summarize a CSV file: row count, empty cells, and per-column stats

positional arguments:
  FILE        path to the CSV file

options:
  -h, --help  show this help message and exit
  --json      print the summary as JSON
"""
CSVSUM_HELP = ("AC-1 command python -m csvsum --help -> stdout 'Contains `FILE` and `--json`, and, after collapsing "
               "whitespace runs, the epilog notes `a column counts as numeric when every non-empty cell is a finite "
               "number` and `the value that appears first in the file is reported`' exit 0")
CSVSUM_PRINTED = """usage: csvsum [-h] [--json] FILE

Summarize a CSV file: row count, empty cells and per-column statistics.

positional arguments:
  FILE        path to the CSV file to summarize

options:
  -h, --help  show this help message and exit
  --json      print the summary as JSON instead of the readable text

Notes: a column counts as numeric when every non-empty cell is a finite
number; when several values tie for most frequent, the value that appears
first in the file is reported.
"""


def _release(line: str, stdout: str, code: int = 0, stderr: str = ""):
    checks, unreadable = interface_contract.parse([line])
    assert unreadable == [], unreadable
    failed: list[str] = []
    unchecked: list[str] = []
    interface_contract._run_each_command(
        checks, "proj", lambda argv, category, where: {"returncode": code, "stdout": stdout, "stderr": stderr},
        failed, unchecked)
    return failed, unchecked


@pytest.mark.parametrize("line, printed", [
    (WORDSTATS_HELP, WORDSTATS_PRINTED),
    (CSVSUM_SHORT_HELP, CSVSUM_SHORT_PRINTED),
    (CSVSUM_HELP, CSVSUM_PRINTED),
])
def test_a_help_text_holding_what_its_description_quotes_keeps_the_line(line, printed):
    assert _release(line, printed) == ([], [])


def test_a_description_whose_quoted_text_was_not_printed_is_unchecked_not_broken():
    failed, unchecked = _release(CSVSUM_SHORT_HELP, CSVSUM_SHORT_PRINTED.replace("per-column stats", "column figures"))

    assert failed == []
    assert len(unchecked) == 1 and "Summarize a CSV file" in unchecked[0]


def test_a_described_line_that_printed_nothing_at_all_is_still_broken():
    failed, unchecked = _release(WORDSTATS_HELP, "")

    assert len(failed) == 1 and failed[0].startswith("[AC-6]") and "printed nothing" in failed[0]
    assert unchecked == []


def test_a_described_line_that_exits_otherwise_is_still_broken():
    failed, _ = _release(WORDSTATS_HELP, "", code=2, stderr="error: unrecognized arguments: --help")

    assert len(failed) == 1 and "exited 2" in failed[0]


def test_a_help_text_written_to_standard_error_is_unchecked_not_broken():
    failed, unchecked = _release(CSVSUM_SHORT_HELP, "", stderr=CSVSUM_SHORT_PRINTED)

    assert failed == []
    assert len(unchecked) == 1 and "standard error" in unchecked[0]


def test_a_line_saying_it_prints_nothing_is_kept_by_a_command_printing_nothing():
    line = "AC-2 command bash notes-api/start.sh (DATA_DIR unset or empty) -> stdout '(empty)' exit 1"

    assert _release(line, "", code=1, stderr="DATA_DIR must be set") == ([], [])


def test_a_line_saying_it_prints_nothing_still_fails_a_command_printing_something():
    line = "AC-2 command bash notes-api/start.sh (DATA_DIR unset or empty) -> stdout '(empty)' exit 1"

    failed, _ = _release(line, "listening on 8000", code=1)

    assert len(failed) == 1 and "listening on 8000" in failed[0]


@pytest.mark.parametrize("line, printed", [
    ("AC-6 command hours --client acme sample.txt -> stdout 'acme 2.5 h Total 2.5 h' exit 0", "acme 2.5 h\ntotal 3 h"),
    ("AC-4 command wordstats sample.txt -> stdout 'error: file not found' exit 0", "words: 2"),
])
def test_a_literal_text_not_printed_is_still_broken(line, printed):
    failed, unchecked = _release(line, printed)

    assert len(failed) == 1 and unchecked == []
