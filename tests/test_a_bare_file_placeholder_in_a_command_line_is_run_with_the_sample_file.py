"""A contract command line written `python -m tool FILE`, the way an argument parser prints its synopsis, is run with
the sample file, not with the word FILE.

Measured on a command-line product that passed every hidden test: all ten command lines of its contract named `FILE`
in capitals with no brackets; the probe ran them with that word as the path, the product answered the usage error
(exit 2) for a file that is not there, and each line was reported as a contract the product does not keep - the run
shipped as not deliverable. Only `<file>` in angle brackets was a placeholder.
"""
from __future__ import annotations

import pytest

from app.acceptance import interface_contract as contract


@pytest.mark.parametrize("word", ["FILE", "PATH", "FILENAME", "INPUT_FILE", "FILE_PATH"])
def test_a_bare_capitalised_file_word_is_given_the_sample_file(word):
    command, decided, reads_the_sample = contract._with_sample_values(f"python -m wordstats --top N {word}")

    assert command == f"python -m wordstats --top 2 {contract.SAMPLE_FILE}"
    assert reads_the_sample and not decided


def test_the_bracketed_placeholder_is_given_the_sample_file_as_before():
    command, _, reads_the_sample = contract._with_sample_values("python -m wordstats <file>")

    assert command == f"python -m wordstats {contract.SAMPLE_FILE}" and reads_the_sample


def test_a_lower_case_word_is_no_placeholder():
    command, _, reads_the_sample = contract._with_sample_values("python -m wordstats file")

    assert command == "python -m wordstats file" and not reads_the_sample
