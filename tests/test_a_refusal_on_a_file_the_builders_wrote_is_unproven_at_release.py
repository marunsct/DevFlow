"""A contract line refusing an input file the product's builders wrote is unproven when the product accepts it (LF.2148).

Measured on a command-line product that passed every hidden test and every edge of its brief: its contract said
`<program> tests/fixtures/not_csv.bin -> exit 1`, and the fixture was the builder's. The builder could write only text,
so the "binary" file held the characters `\\x00\\x01\\x02` on lines - valid CSV - and the product rightly read it and
exited 0. The locked suite, writing real bytes of its own, passed; the release called the contract broken on a file
nobody the harness controls vouches for. A file the harness locked, one a contract line wrote while the probe ran, and
one whose bytes are checkably what the line says still hold the product to the line.
"""
from __future__ import annotations

import hashlib
import json
import re

from app.acceptance import interface_contract
from app.acceptance.interface_contract import Check
from app.acceptance.suite import STATE_FILE

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
FIXTURE = "tests/fixtures/not_csv.bin"
#: What a builder writing only text puts in a "binary" fixture: the escapes as characters.
WRITTEN_AS_TEXT = "\\x00\\x01\\x02\\x03\n\\xff\\xfe\\xfd\n"


def _check(command: str, exit_code: int = 1) -> Check:
    return Check(criterion="AC-5", kind="command", line=f"AC-5 command {command} -> exit {exit_code}",
                 command=command, exit_code=exit_code)


def _fixture(tmp_path, content: str | bytes = WRITTEN_AS_TEXT, name: str = FIXTURE):
    path = tmp_path / "proj" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    (path.write_bytes if isinstance(content, bytes) else path.write_text)(content)
    return path


def _release(tmp_path, checks, code=0, runner=None):
    (tmp_path / "proj").mkdir(exist_ok=True)
    failed: list[str] = []
    unchecked: list[str] = []
    interface_contract._run_each_command(
        checks, "proj", runner or (lambda argv, category, where: {"returncode": code, "stdout": ""}),
        failed, unchecked, brief="Input that is not CSV: an error and exit status 1.", root=tmp_path)
    return failed, unchecked


def test_a_refusal_the_product_answers_on_the_builders_text_fixture_is_unchecked(tmp_path):
    _fixture(tmp_path)
    failed, unchecked = _release(tmp_path, [_check(f"python -m csvsum {FIXTURE}")])
    assert failed == []
    assert len(unchecked) == 1 and FIXTURE in unchecked[0] and "neither wrote nor locked" in unchecked[0]
    assert not BANNED.search(unchecked[0])


def test_the_same_file_locked_by_the_harness_still_fails_the_line(tmp_path):
    path = _fixture(tmp_path)
    state = tmp_path / STATE_FILE
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({"lock": {f"proj/{FIXTURE}": hashlib.sha256(path.read_bytes()).hexdigest()}}))
    failed, unchecked = _release(tmp_path, [_check(f"python -m csvsum {FIXTURE}")])
    assert unchecked == [] and len(failed) == 1 and "a success where the line requires a failure" in failed[0]


def test_a_file_an_earlier_line_wrote_while_the_probe_ran_still_fails_the_line(tmp_path):
    def runner(argv, category, where):
        if "export" in argv:
            _fixture(tmp_path, "a,b\n1,2\n", "out.dat")
        return {"returncode": 0, "stdout": ""}

    failed, unchecked = _release(tmp_path, [_check("python -m csvsum export out.dat", 0),
                                            _check("python -m csvsum --strict out.dat")], runner=runner)
    assert unchecked == [] and len(failed) == 1 and "out.dat" in failed[0]


def test_a_fixture_holding_the_bytes_its_line_names_still_fails_the_line(tmp_path):
    _fixture(tmp_path, b"\x00\x01\x02\xff\xfe\xfd\x00garbage")
    failed, unchecked = _release(tmp_path, [_check(f"python -m csvsum {FIXTURE}")])
    assert unchecked == [] and len(failed) == 1


def test_the_program_s_own_code_is_no_input_and_the_line_still_fails(tmp_path):
    _fixture(tmp_path, "print('hi')\n", "main.py")
    failed, unchecked = _release(tmp_path, [_check("python main.py --strict")])
    assert unchecked == [] and len(failed) == 1


def test_a_refusal_answered_with_a_code_the_brief_does_not_set_stays_a_failure(tmp_path):
    _fixture(tmp_path)
    failed, unchecked = _release(tmp_path, [_check(f"python -m csvsum {FIXTURE}")], code=2)
    assert unchecked == [] and len(failed) == 1 and "it exited 2" in failed[0]
