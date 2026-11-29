"""The review of the acceptance suite reads the suite's own files, whatever they are called (LF.1795, LF.1796).

Measured: the QA lead's review asked for the helper module its tests import (`acceptance/_helpers.py`), named like no
test, and was refused it as "the product's own code" - while the project memory's outline told it to read that file
by range. Across the stored transcripts 47 of 112 such refusals, in 5 of 20 runs, were files inside the suite's own
folder (Python helpers, a JavaScript fixtures module, a service starter). And the refused read ran on: one review sent
it 19 times in two minutes, because the refusal opens "Not read:", which the identical-refusal rung did not count.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from app.agents import reads_of_the_product
from app.agents.settled_answer import _a_tool_refused_identically


def _a_workspace(tmp_path, project: str = "tasks-api", folder: str = "acceptance"):
    (tmp_path / ".harness").mkdir()
    (tmp_path / ".harness" / "stack-pack.json").write_text(
        json.dumps({"pack": "python-http-api", "project": project, "acceptance_dir": folder}), encoding="utf-8")
    return tmp_path


def _read(middleware, path: str, tool: str = "read_file") -> str:
    args = {"file_path": path} if tool == "read_file" else {"command": ["cat", path]}
    call = SimpleNamespace(tool_call={"name": tool, "id": "r1", "args": args})
    return str(middleware.wrap_tool_call(call, lambda request: ToolMessage(content="read", tool_call_id="r1")).content)


@pytest.mark.parametrize("path", [
    "/tasks-api/acceptance/_helpers.py",
    "tasks-api/acceptance/helpers.py",
    "tasks-api/acceptance/fixtures.js",
    "tasks-api/acceptance/support/service.cjs",
    "./tasks-api/acceptance/_helpers.py",
])
def test_a_file_inside_the_suite_s_folder_is_read_whatever_it_is_called(tmp_path, path):
    middleware = reads_of_the_product.build_middleware(str(_a_workspace(tmp_path)))

    assert _read(middleware, path) == "read"


def test_a_command_that_only_reads_a_suite_helper_is_not_refused_either(tmp_path):
    middleware = reads_of_the_product.build_middleware(str(_a_workspace(tmp_path)))

    assert _read(middleware, "tasks-api/acceptance/_helpers.py", tool="run_terminal_command") == "read"


@pytest.mark.parametrize("path", ["tasks-api/app/main.py", "tasks-api/acceptance_rules.py", "tasks-api/start.js"])
def test_the_product_s_own_code_is_still_refused(tmp_path, path):
    middleware = reads_of_the_product.build_middleware(str(_a_workspace(tmp_path)))

    assert _read(middleware, path).startswith("Not read:")


def test_the_suite_s_folder_is_the_one_the_pack_named(tmp_path):
    middleware = reads_of_the_product.build_middleware(str(_a_workspace(tmp_path, folder="e2e-suite")))

    assert _read(middleware, "tasks-api/e2e-suite/helpers.py") == "read"
    assert _read(middleware, "tasks-api/acceptance/helpers.py").startswith("Not read:")


def test_a_read_of_the_product_refused_again_and_again_is_one_loop():
    """The measured stage: one file asked for with changing ranges, each refused the same way."""
    messages = []
    for n, window in enumerate([{}, {}, {"offset": 0, "limit": 154}, {"limit": 40, "offset": 0}, {}, {"limit": 40}]):
        path = "tasks-api/app/main.py"
        messages.append(AIMessage(content="", tool_calls=[{"id": f"c{n}", "name": "read_file",
                                                            "args": {"file_path": path, **window}}]))
        messages.append(ToolMessage(tool_call_id=f"c{n}", name="read_file", status="error",
                                    content=reads_of_the_product.REFUSED.format(path=path)))

    assert _a_tool_refused_identically(messages) == ("read_file", 6)


def test_a_read_that_succeeded_is_no_refusal():
    messages = []
    for n in range(6):
        messages.append(AIMessage(content="", tool_calls=[{"id": f"c{n}", "name": "read_file",
                                                            "args": {"file_path": f"docs/{n}.md"}}]))
        messages.append(ToolMessage(tool_call_id=f"c{n}", name="read_file", content=f"Not read before: {n}"))

    assert _a_tool_refused_identically(messages) is None
