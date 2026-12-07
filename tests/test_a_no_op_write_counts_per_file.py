"""A write that changes nothing, or an edit that fails, counts per file, not per argument sent.

One run's `specialist_backend_0` wrote `docs/README.md` ten times: written twice, then unchanged, unchanged, refused,
refused, then - one trailing newline removed, which changes nothing - unchanged twice more and refused again. The
counter was keyed on the tool's arguments, which include `content`, so removing a single byte started a fresh count.
Edits failing to find their passage were counted the same way, and a stage that cannot find a passage sends a
different one each time: ten retries in `test_round_1`, seven in `specialist_testing_2`, against one file each.
"""

import pytest

from app.agents import stage_memory
from app.agents.repeated_queries import NO_OP_WRITES_BEFORE_REFUSING, build_repeated_query_middleware

UNCHANGED = ('{"path": "docs/README.md", "status": "unchanged", "detail": "This file already contained exactly this '
             'content, so nothing was rewritten."}')
NOT_FOUND = '{"error": "Could not find that text in \'%s\'."}'


class _Result:
    def __init__(self, content):
        self.content = content
        self.status = "success"

    def model_copy(self, update=None):
        copy = _Result(self.content)
        for key, value in (update or {}).items():
            setattr(copy, key, value)
        return copy


class _Request:
    def __init__(self, name, args):
        self.tool_call = {"name": name, "args": args, "id": "c1"}


@pytest.fixture
def middleware():
    stage_memory.forget_everything()
    return build_repeated_query_middleware()


def _call(middleware, name, answered, **args):
    """One tool call as the stage makes it; `answered` is what the tool replied."""
    return middleware.wrap_tool_call(_Request(name, args), lambda _r: _Result(answered)).content


def _write(middleware, content, path="docs/README.md", answered=UNCHANGED):
    return _call(middleware, "write_artifact", answered, relative_path=path, content=content)


def test_changing_one_byte_does_not_reset_the_count(middleware):
    first = _write(middleware, "# Title\n")
    for _ in range(NO_OP_WRITES_BEFORE_REFUSING - 1):
        _write(middleware, "# Title\n")

    after = _write(middleware, "# Title")

    assert "Refusing this write" not in first
    assert "Refusing this write" in after


def test_a_different_file_keeps_its_own_count(middleware):
    for _ in range(NO_OP_WRITES_BEFORE_REFUSING + 1):
        _write(middleware, "# Title\n")

    assert "Refusing this write" not in _write(middleware, "x", path="docs/OTHER.md")


def test_a_write_that_actually_changed_the_file_is_never_refused(middleware):
    written = '{"path": "docs/README.md", "status": "written", "summary": "x"}'

    results = [_write(middleware, f"# {index}\n", answered=written) for index in range(6)]

    assert not any("Refusing this write" in result for result in results)


def test_an_edit_already_in_the_file_counts_as_one_that_changed_nothing(middleware):
    """Measured on one run: a fixer sent an edit already in the file six times in two minutes."""
    applied = ('{"path": "public/main.js", "status": "already_applied", "summary": "x", "lines": 164, '
               '"detail": "This edit is already in \'public/main.js\'."}')

    results = [_call(middleware, "edit_artifact", applied, relative_path="public/main.js", find="a", replace="b")
               for _ in range(NO_OP_WRITES_BEFORE_REFUSING + 1)]

    assert "Refusing this write" in results[-1]


def test_repeated_edit_failures_count_by_file_not_by_the_passage_sent(middleware):
    results = [_call(middleware, "edit_artifact", NOT_FOUND % "a.js", relative_path="a.js", find=find, replace="r")
               for find in ("x", "y", "z")]

    assert "failed the same way" in results[-1]


def test_repeated_failures_on_another_file_keep_their_own_count(middleware):
    for _ in range(3):
        _call(middleware, "edit_artifact", NOT_FOUND % "a.js", relative_path="a.js", find="x", replace="y")

    other = _call(middleware, "edit_artifact", NOT_FOUND % "b.js", relative_path="b.js", find="p", replace="q")

    assert "failed the same way" not in other
