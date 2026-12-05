"""The byte-order-mark probe asks a product that reads text files however its specification writes the command, and
a product it cannot ask is named in the verdict notes, never passed in silence.

Measured on a release-candidate run: a command-line tool reading a spreadsheet's export kept the file's byte order
mark in its first column's name and was delivered with the loss unnamed, after the same probe had held on several
runs. Its specification wrote every contract line in prose (`AC-1 CLI: python -m <package> <file_path> [--json]`,
`AC-8 Verify row count -> command python -m <package> valid.csv -> stdout 'Rows: N'`), so the locked contract held no
command line and the probe, which read only those, had nothing to run and said nothing. The brief itself named the
command (`python -m <package> <file>`). And the file was written by the per-file drafter, which was never told the mark
is not part of the text.
"""
from __future__ import annotations

import re
import subprocess
import sys
from types import SimpleNamespace

import pytest

from app import completion_verdict
from app.acceptance import encoding_mark_probe as em
from app.acceptance import interface_contract as ic
from app.acceptance import probes_at_release
from app.acceptance import suite
from app.graph import drafting
from app.stacks import contract

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: A column-summary tool: prints its file's column names. `READS` is how it opens the file; it refuses a file the
#: brief calls bad (`invalid.csv` is never given to it here).
TOOL = '''import sys
args = [a for a in sys.argv[1:] if not a.startswith("-")]
text = open(args[0], encoding=READS).read()
print("Columns:")
for name in text.splitlines()[0].split(","):
    print("  " + name + ":")
'''
#: A checker the brief makes refuse any byte that is not plain ASCII, so it rightly refuses a file with the mark.
ASCII_ONLY = '''import sys
data = open(sys.argv[1], "rb").read()
sys.exit(1 if any(b > 127 for b in data) else 0)
'''
BRIEF = "Every week I get CSV exports. I'd like to run it as `python3 colstat.py <file>` and see its columns."


def _tool(reads: str) -> str:
    return TOOL.replace("READS", repr(reads))


def _project(tmp_path, monkeypatch, program: str, lines: list[str], brief: str | None = BRIEF, criteria=()):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "colstat.py").write_text(program)
    monkeypatch.setattr(contract, "the_pack", lambda root: (SimpleNamespace(probe_runner="pytest"),
                                                            {"project": "app", "package": "colstat"}))
    if criteria:
        state = suite._state(tmp_path)
        state["criteria"] = [{"id": f"AC-{n}", "text": text} for n, text in enumerate(criteria, 1)]
        suite._save_state(tmp_path, state)
    ic.record_at_lock(tmp_path, lines, brief=brief)


def _runner(tmp_path):
    """The sandbox's runner, run here: the command in the product's folder, `python3` as this interpreter."""
    def run(argv, role, project):
        argv = [sys.executable if argv[0] == "python3" else argv[0], *argv[1:]]
        done = subprocess.run(argv, cwd=tmp_path / project, capture_output=True, text=True, encoding="utf-8",
                              timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}
    return run


#: The contract as the measured specification wrote it: in prose, with an optional flag, and with a command line
#: naming a concrete file after a label; none of it follows a contract form.
PROSE = ["AC-1 CLI: python3 colstat.py <file_path> [--json]",
         "AC-2 Argument <file_path> is a positional string argument specifying the path to the CSV file",
         "AC-3 Exit code 1 when the file does not exist or cannot be read"]
LABELLED = ["AC-8 Verify columns heading -> command python3 colstat.py valid.csv -> stdout 'Columns:'"]


@pytest.mark.parametrize("lines, brief, criteria", [
    (PROSE, None, ()),
    (LABELLED, None, ()),
    (["AC-1 It prints each column's name"], BRIEF, ()),
    (["AC-1 It prints each column's name"], None, ["User can run `python3 colstat.py <csv_file>` to see the columns"]),
], ids=["a prose contract line", "a labelled line with a concrete file", "the brief", "a criterion"])
def test_a_tool_keeping_the_mark_is_found_however_its_command_is_written(tmp_path, monkeypatch, lines, brief,
                                                                           criteria):
    _project(tmp_path, monkeypatch, _tool("utf-8"), lines, brief, criteria)

    found = em.encoding_mark_errors(tmp_path, runner=_runner(tmp_path))

    assert [e["kind"] for e in found] == ["shown"]
    assert "\\ufefflabel" in found[0]["shown"]
    assert "colstat.py" in found[0]["command"]
    assert not list((tmp_path / "app").glob(".encoding-mark-sample*"))


def test_a_tool_dropping_the_mark_passes_when_its_command_is_written_in_prose(tmp_path, monkeypatch):
    _project(tmp_path, monkeypatch, _tool("utf-8-sig"), PROSE, None)

    assert em.encoding_mark_errors(tmp_path, runner=_runner(tmp_path)) == []


def test_a_program_the_brief_makes_refuse_bytes_is_not_claimed(tmp_path, monkeypatch):
    brief = "A checker: `python3 colstat.py <file>` exits 1 when the file holds any byte that is not plain ASCII."
    _project(tmp_path, monkeypatch, ASCII_ONLY, ["AC-1 command python3 colstat.py <file> -> exit 0"], brief)

    assert not em.encoding_mark_errors(tmp_path, runner=_runner(tmp_path))
    assert not probes_at_release.what_the_probes_still_find(tmp_path, runner=_runner(tmp_path))


def test_a_failure_line_whose_sample_is_refused_without_the_mark_is_not_claimed(tmp_path, monkeypatch):
    """A line holding a refusal: the plain sample refused as the line says and the marked one read is no loss of
    the mark - only a file read without the mark and refused with it is."""
    program = 'import sys\ntext = open(sys.argv[1], encoding="utf-8").read()\nsys.exit(0 if text[0] == "\\ufeff" else 1)\n'
    _project(tmp_path, monkeypatch, program, ["AC-2 command python3 colstat.py <file> -> exit 1"], None)

    assert not em.encoding_mark_errors(tmp_path, runner=_runner(tmp_path))


@pytest.mark.parametrize("outcome", [{}, {"returncode": 127, "stdout": ""}],
                         ids=["no exit code", "the command is not found"])
def test_a_product_reading_text_files_the_probe_cannot_ask_is_named_in_the_notes(tmp_path, monkeypatch, outcome):
    _project(tmp_path, monkeypatch, _tool("utf-8"), PROSE, BRIEF)
    for name in ("EDGE_PROBE", "WRONG_SHAPE_BODY_PROBE", "CONCURRENT_WRITE_PROBE", "PAGE_PROBE"):
        monkeypatch.setenv(name, "off")

    gaps = probes_at_release.what_the_probes_still_find(tmp_path, runner=lambda argv, role, project: outcome)

    named = [gap for gap in gaps if "byte order mark" in gap]
    assert len(named) == 1 and "colstat.py" in named[0]
    assert completion_verdict.verdict(named) == completion_verdict.DELIVERED
    assert not BANNED.search(named[0])


def test_a_product_that_reads_no_file_gets_no_note(tmp_path, monkeypatch):
    _project(tmp_path, monkeypatch, _tool("utf-8"), ["AC-1 command python3 colstat.py --version -> exit 0"],
             "A tool that prints its version: `python3 colstat.py --version`.")

    assert em.encoding_mark_errors(tmp_path, runner=lambda argv, role, project: {}) is None
    assert not probes_at_release.what_the_probes_still_find(tmp_path, runner=lambda argv, role, project: {})


def _draft(tmp_path, path: str) -> str:
    order = SimpleNamespace(task_description="Read the export and summarise it", acceptance_criteria=[], files=[path])
    return drafting.draft_request(tmp_path, path, order, None, SimpleNamespace(language="Python"))


def test_a_product_file_s_draft_is_told_the_mark_is_not_part_of_the_text(tmp_path):
    drafted, test_draft = _draft(tmp_path, "app/colstat/reader.py"), _draft(tmp_path, "app/tests/test_reader.py")

    assert "byte order mark" in drafted and "utf-8-sig" in drafted
    assert "byte order mark" not in test_draft


def test_the_draft_s_rule_on_the_mark_avoids_the_banned_words(tmp_path):
    drafted = _draft(tmp_path, "app/colstat/reader.py")
    rule = " ".join(p for p in drafted.split("\n\n") if "byte order mark" in p)

    assert rule and not BANNED.search(rule)
