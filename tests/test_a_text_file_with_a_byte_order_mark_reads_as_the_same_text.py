"""A text file that begins with a byte order mark is read as the same text without it, or a probe says it is not.

Measured in one release-candidate batch: a command-line tool reading a spreadsheet's export kept the file's byte
order mark in its first column's name, and was delivered with the loss unnamed. Its contract's command lines named
their files as placeholders of a kind (`<data_file.csv>`), which no check gave a sample for, so none of them ran. The
probe runs each such line on one sample, as written and with the mark before it, and claims only what no brief can
mean: the mark printed as text, or a file the line reads refused for carrying it.
"""
from __future__ import annotations

import re
import subprocess
import sys
from types import SimpleNamespace

from app import completion_verdict
from app.acceptance import encoding_mark_probe as em
from app.acceptance import interface_contract as ic
from app.acceptance import probes_at_release
from app.acceptance import suite
from app.agents.specialists import SpecialistOutput
from app.graph import acceptance_nodes, workflow
from app.stacks import contract

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: A column-summary tool: prints its file's column names as JSON. `READS` is how it opens the file.
TOOL = '''import json, sys
text = open(sys.argv[1], encoding=READS).read()
if REFUSES and text.startswith("\\ufeff"):
    sys.exit(2)
print(json.dumps({"columns": text.splitlines()[0].split(",")}))
'''
#: A tool that copies its file out as it is.
COPIES = "import sys\nsys.stdout.write(open(sys.argv[1], encoding='utf-8').read())\n"
LINES = ["AC-1 command python3 colstat.py <data_file.csv> --json -> exit 0",
         "AC-2 command python3 colstat.py missing.csv -> exit 1"]


def _project(tmp_path, monkeypatch, program: str):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "colstat.py").write_text(program)
    monkeypatch.setattr(contract, "the_pack", lambda root: (SimpleNamespace(probe_runner="pytest"), {"project": "app"}))
    ic.record_at_lock(tmp_path, LINES)


def _tool(reads: str, refuses: bool = False) -> str:
    return TOOL.replace("READS", repr(reads)).replace("REFUSES", str(refuses))


def _runner(tmp_path):
    """The sandbox's runner, run here: the command in the product's folder, `python3` as this interpreter."""
    def run(argv, role, project):
        argv = [sys.executable if argv[0] == "python3" else argv[0], *argv[1:]]
        done = subprocess.run(argv, cwd=tmp_path / project, capture_output=True, text=True, encoding="utf-8",
                              timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}
    return run


def test_a_tool_that_keeps_the_mark_in_its_first_column_is_found(tmp_path, monkeypatch):
    _project(tmp_path, monkeypatch, _tool("utf-8"))

    found = em.encoding_mark_errors(tmp_path, runner=_runner(tmp_path))

    assert [(e["command"], e["kind"]) for e in found] == [("python3 colstat.py <data_file.csv> --json", "shown")]
    assert "\\ufefflabel" in found[0]["shown"]
    assert not list((tmp_path / "app").glob(".encoding-mark-sample*"))  # the sample is not left behind


def test_a_tool_that_refuses_a_file_for_its_mark_is_found(tmp_path, monkeypatch):
    _project(tmp_path, monkeypatch, _tool("utf-8", refuses=True))

    found = em.encoding_mark_errors(tmp_path, runner=_runner(tmp_path))

    assert [(e["kind"], e["plain_code"], e["marked_code"]) for e in found] == [("not_read", 0, 2)]


def test_a_tool_that_drops_the_mark_passes_and_one_that_copies_its_input_is_not_claimed(tmp_path, monkeypatch):
    (tmp_path / "drops").mkdir()
    (tmp_path / "copies").mkdir()
    _project(tmp_path / "drops", monkeypatch, _tool("utf-8-sig"))
    _project(tmp_path / "copies", monkeypatch, COPIES)

    assert em.encoding_mark_errors(tmp_path / "drops", runner=_runner(tmp_path / "drops")) == []
    assert em.encoding_mark_errors(tmp_path / "copies", runner=_runner(tmp_path / "copies")) == []


def test_at_release_the_finding_blocks_and_names_the_command(tmp_path, monkeypatch):
    _project(tmp_path, monkeypatch, _tool("utf-8"))
    for name in ("EDGE_PROBE", "WRONG_SHAPE_BODY_PROBE", "CONCURRENT_WRITE_PROBE", "PAGE_PROBE"):
        monkeypatch.setenv(name, "off")

    gaps = probes_at_release.what_the_probes_still_find(tmp_path, runner=_runner(tmp_path))

    marked = [gap for gap in gaps if em.ENCODING_MARK_READ in gap]
    assert len(marked) == 1 and "`python3 colstat.py <data_file.csv> --json`" in marked[0]
    assert completion_verdict.verdict(marked) == completion_verdict.NOT_DELIVERABLE
    assert not BANNED.search(marked[0])


def test_a_green_round_raises_it_for_a_fixer_and_the_probe_settles_it(tmp_path, monkeypatch):
    _project(tmp_path, monkeypatch, _tool("utf-8"))
    monkeypatch.setattr(acceptance_nodes.suite, "is_locked", lambda root: True)
    monkeypatch.setattr(suite, "_sandbox_runner", lambda root: _runner(tmp_path))  # the sandbox, run here
    for name in ("server_errors", "bad_body_errors", "emptied_field_errors", "kept_empty_errors"):
        monkeypatch.setattr(ic, name, lambda root, runner=None: [])
    for name in ("EDGE_PROBE", "WRONG_SHAPE_BODY_PROBE", "CONCURRENT_WRITE_PROBE"):
        monkeypatch.setenv(name, "off")
    monkeypatch.setenv("CONTRACT_SERVER_ERRORS_AT_A_ROUND", "on")
    state ={"repository": SimpleNamespace(root_path=str(tmp_path)), "document": None}
    green = SpecialistOutput(changed_files=[], defects=[], decisions=[])
    milestone = SimpleNamespace(delegated_tasks=[], milestone_scope=[])

    raised = workflow._with_the_contract_s_server_errors(state, green, milestone).defects

    assert [d.description.startswith(em.ENCODING_MARK_READ) for d in raised] == [True]
    assert not BANNED.search(" ".join([raised[0].description, raised[0].reproduction_steps,
                                       raised[0].expected_behavior, raised[0].actual_behavior]))
    assert ic.still_raised(tmp_path, raised[0].description) is True
    (tmp_path / "app" / "colstat.py").write_text(_tool("utf-8-sig"))
    assert ic.still_raised(tmp_path, raised[0].description) is False
