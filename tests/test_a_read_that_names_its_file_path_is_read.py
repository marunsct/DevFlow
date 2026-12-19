"""A read that names its file `path`, as the other file tools do, reads that file.

`ls`, `glob` and `grep` take `path`; `read_file` takes `file_path`. Measured over one day's runs: 31 reads sent
`path`, each answered "file_path: Field required" and sent again.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

pytest.importorskip("deepagents")

from app.agents.workspace_paths import rewrite_tool_arguments  # noqa: E402


def _what_the_reader_is_given(tmp_path, **args) -> str:
    from deepagents.middleware.filesystem import FilesystemMiddleware

    from app.agents.workspace_backend import WorkspaceBackend
    from app.agents.workspace_paths import build_workspace_path_middleware

    filesystem = FilesystemMiddleware(backend=WorkspaceBackend(root_dir=str(tmp_path), virtual_mode=True))
    read_file = {tool.name: tool for tool in filesystem.tools}["read_file"]

    class _Request:
        def __init__(self, call: dict) -> None:
            self.tool_call = call

        def override(self, tool_call: dict) -> "_Request":
            return _Request(tool_call)

    def handler(request):
        return read_file.func(runtime=SimpleNamespace(tool_call_id="call-1"), **request.tool_call["args"])

    request = _Request({"name": "read_file", "args": args, "id": "call-1"})
    return build_workspace_path_middleware(str(tmp_path)).wrap_tool_call(request, handler).content


def test_the_file_named_by_path_is_read(tmp_path):
    (tmp_path / "notes.md").write_text("the first line\n", encoding="utf-8")

    assert "the first line" in _what_the_reader_is_given(tmp_path, path="/notes.md")


def test_a_file_path_given_is_not_replaced_by_another_argument(tmp_path):
    changed = rewrite_tool_arguments("read_file", {"file_path": "a.md", "path": "b.md"}, str(tmp_path))

    assert changed["file_path"] == "a.md"


@pytest.mark.parametrize("name", ["ls", "glob", "grep"])
def test_a_tool_that_takes_path_keeps_it(tmp_path, name):
    changed = rewrite_tool_arguments(name, {"path": "src", "pattern": "x"}, str(tmp_path))

    assert changed["path"] == "src" and "file_path" not in changed
