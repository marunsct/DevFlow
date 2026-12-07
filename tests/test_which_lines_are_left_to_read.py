""""A range you have NOT read still works" named no range.

The refusal at the top of the read ladder told a stage to ask for a range it had
not read, and named neither the ranges already served nor the length of the file.
There was no way to choose one except by guessing, and a stage that guesses asks
for the same range again.

Measured on one run, whose `specialist_documentation_5` sent

    read_file  task-manager/app.js  offset=50  limit=50

28 times, refused on every one after the twelfth. It was the largest single waste
in that run. The harness knew both halves: the served line numbers are in stage
memory and the length is the file in front of it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.agents import stage_memory
from app.agents.workspace_backend import REPEATED_READS_BEFORE_REFUSING, WorkspaceBackend


@pytest.fixture
def a_stage(monkeypatch):
    stage_memory.forget_everything()
    monkeypatch.setattr(stage_memory, "current_stage_key", lambda: ("t-1", "specialist_documentation_5"))
    yield
    stage_memory.forget_everything()


def _a_file(root: Path, name: str, lines: int) -> WorkspaceBackend:
    (root / name).write_text("".join(f"line {n}\n" for n in range(1, lines + 1)), encoding="utf-8")
    return WorkspaceBackend(root_dir=str(root), virtual_mode=True)


def _refused(backend: WorkspaceBackend, path: str, windows: list[dict]) -> str:
    """Read each window, then repeat the last until the ladder refuses it; the refusal."""
    for window in windows:
        backend.read(path, **window)
    for _ in range(REPEATED_READS_BEFORE_REFUSING + 12):
        result = backend.read(path, **windows[-1])
        if getattr(result, "error", None):
            return result.error
    raise AssertionError("the repeated read was never refused")


@pytest.mark.parametrize(("windows", "said"), [
    ([{"offset": 0, "limit": 100}],
     ["You have been given lines 1-100 of 214", "have NOT been given are 101-214"]),
    # A stage reads in slices, so the answer has to collapse them.
    ([{"offset": 0, "limit": 20}, {"offset": 50, "limit": 20}, {"offset": 100, "limit": 10}],
     ["lines 1-20, 51-70, 101-110 of 214", "21-50, 71-100, 111-214"]),
    # Which is a different instruction: stop reading, not read elsewhere.
    ([{"offset": 0, "limit": 400}], ["which is the whole file (214 lines)", "no range of it left to read"]),
], ids=["one-window", "scattered-windows", "the-whole-file"])
def test_the_refusal_names_the_lines_given_and_the_lines_left(tmp_path, a_stage, windows, said):
    message = _refused(_a_file(tmp_path, "app.js", 214), "/app.js", windows)

    for words in said:
        assert words in message
    # The rest of the refusal survives: the ways out.
    assert "`blockers`" in message and "`grep`" in message


@pytest.mark.parametrize("windows", [[{}], [{"offset": 50, "limit": 50}]], ids=["the-whole-file", "one-window"])
def test_a_refused_read_names_the_file_s_length(tmp_path, a_stage, windows):
    """A refusal that forgot the length would silently lose the whole answer: read again and again until refused."""
    message = _refused(_a_file(tmp_path, "app.js", 214), "/app.js", [{"offset": 0, "limit": 20}, *windows])

    assert "Refusing to read" in message and "214" in message


def test_the_length_is_the_file_s_not_the_window_s(tmp_path, a_stage):
    """A ranged read passed the length of its window as the file's length.

    Measured on one run's `test_round_0`, refused `offset=241 limit=35` on a
    271-line `index.html`:

        You have been given lines 1-271, which is the whole file (31 lines).
    """
    backend = _a_file(tmp_path, "index.html", 271)

    message = _refused(backend, "/index.html", [{"offset": 0, "limit": 400}, {"offset": 240, "limit": 35}])

    assert "which is the whole file (271 lines)" in message
    assert "(31 lines)" not in message
