"""A library's call line whose result is an error value (`-> ValueError("time is empty")`) is kept by that raise.

Measured on one library release: ten lines such as `AC-5 call openhours.parse_time("") -> ValueError("time is empty")`
were reported as a broken contract - "it raised ValueError: time is empty" - by a product doing exactly what each line
says: the expected result was read as a value to compare a return against, so every raise failed it. The raise is
matched on its type and, where the line gives one, its message; a raise of another type, a return, or a different
literal message still breaks the line.

The library is a small real package; only the sandbox is replaced, by a runner that runs the harness's own call script
with the interpreter running this suite (and `node` for the JavaScript one).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import textwrap
from types import SimpleNamespace

import pytest

from app.acceptance import contract_calls, interface_contract
from app.stacks import pack_named

PYTHON_LIBRARY = textwrap.dedent('''
    __all__ = ["parse_time"]


    def parse_time(text):
        if not isinstance(text, str):
            raise ValueError(f"time must be a string, not {type(text).__name__}")
        if not text.strip():
            raise ValueError("time is empty")
        hours, minutes = text.split(":")
        if int(hours) > 23:
            raise ValueError(f"invalid time: {text}")
        return int(hours) * 60 + int(minutes)
''')

NODE_LIBRARY = textwrap.dedent('''
    export function parseTime(text) {
      if (!text.trim()) throw new RangeError("time is empty");
      const [h, m] = text.split(":").map(Number);
      return h * 60 + m;
    }
''')


def _run_here(tmp_path, program):
    def runner(argv, category, working_directory):
        done = subprocess.run([program, *argv[1:]], cwd=tmp_path / working_directory, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}

    return runner


def _python_release(tmp_path, lines):
    package = tmp_path / "openhours" / "openhours"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(PYTHON_LIBRARY)
    checks, unread = interface_contract.parse(lines)
    assert unread == []
    return contract_calls.made(checks, tmp_path, "openhours", pack_named("python-library"), {"package": "openhours"},
                               _run_here(tmp_path, sys.executable))


def _node_release(tmp_path, lines):
    project = tmp_path / "hours"
    project.mkdir()
    (project / "package.json").write_text('{"name": "hours", "type": "module", "exports": "./index.js"}')
    (project / "index.js").write_text(NODE_LIBRARY)
    # A package reaches its own exports by its name from inside its folder only through node_modules: linked here.
    (project / "node_modules").mkdir()
    (project / "node_modules" / "hours").symlink_to(project, target_is_directory=True)
    checks, unread = interface_contract.parse(lines)
    assert unread == []
    # No JavaScript library pack ships yet; the call runner is chosen by the pack's kind and language alone.
    pack = SimpleNamespace(kind="library", language="javascript")
    return contract_calls.made(checks, tmp_path, "hours", pack, {}, _run_here(tmp_path, "node"))


# As the release wrote them, each answered by the raise the line names.
THE_RELEASE_S_LINES = [
    'AC-5 call openhours.parse_time("") -> ValueError("time is empty")',
    'AC-5 call openhours.parse_time(" ") -> ValueError("time is empty")',
    'AC-5 call openhours.parse_time("24:00") -> ValueError("invalid time: 24:00")',
    'AC-5 call openhours.parse_time(9) -> ValueError("time must be a string, not int")',
    'AC-5 call openhours.parse_time(None) -> ValueError("time must be a string, not NoneType")',
]


@pytest.mark.parametrize("line", THE_RELEASE_S_LINES)
def test_a_raise_of_the_error_value_the_line_gives_keeps_it(tmp_path, line):
    assert _python_release(tmp_path, [line]) == ([], [])


def test_an_error_value_with_no_message_is_kept_by_any_raise_of_its_type(tmp_path):
    assert _python_release(tmp_path, ['AC-5 call openhours.parse_time("") -> ValueError()']) == ([], [])


@pytest.mark.parametrize("line, said", [
    ('AC-5 call openhours.parse_time("") -> TypeError("time is empty")', "raised ValueError"),
    ('AC-5 call openhours.parse_time("09:30") -> ValueError("invalid time: 09:30")', "returned 570"),
    ('AC-5 call openhours.parse_time("24:00") -> ValueError("24:00")', "raised ValueError: invalid time: 24:00"),
])
def test_another_raise_a_return_or_another_literal_message_still_breaks_the_line(tmp_path, line, said):
    failed, unchecked = _python_release(tmp_path, [line])

    assert unchecked == [] and len(failed) == 1 and said in failed[0][1]


def test_another_message_written_as_prose_is_unchecked_not_broken(tmp_path):
    line = 'AC-5 call openhours.parse_time("24:00") -> ValueError("a message naming the hour that is out of range")'

    failed, unchecked = _python_release(tmp_path, [line])

    assert failed == [] and len(unchecked) == 1 and "invalid time: 24:00" in unchecked[0]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_a_javascript_error_value_is_matched_against_the_throw(tmp_path):
    kept = 'AC-2 call parseTime("") -> RangeError("time is empty")'
    other_type = 'AC-3 call parseTime(" ") -> TypeError("time is empty")'

    failed, unchecked = _node_release(tmp_path, [kept, other_type])

    assert unchecked == [] and [check.line for check, _ in failed] == [other_type]
