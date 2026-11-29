"""A stage that judges a suite reads the tests and the documents, never the product's own code (LF.1531).

The QA lead's prompt says "Do not judge the product: whatever part of it is built, it is not the standard ... Never
open its files, even one a test imports". It was only said. Measured on a medium run: the review of a suite written
before its sprint was built sent it back four times, judging the tests by the product as it stood - "the service
returns 405 (Method Not Allowed)" for routes the sprint was about to build, and "models.py has version =
Column(Integer, default=0)" read from the code. A run waited for a person after five rounds.

So a read of a file `file_kinds.classify_file` calls the product's own code ("application") is refused by name for
such a stage - by `read_file` or by a command that only reads it (`shell_reads`, LF.1525); its tests, documents, configuration and the suite's own files still read as before.

The suite's own files are decided by where they are, not by their names (LF.1795). A helper the suite's tests import -
`acceptance/_helpers.py`, `acceptance/fixtures.js` - is named like no test, so `classify_file` calls it "application",
and the review was refused the suite it was asked to judge: measured across the stored transcripts, 47 of 112 such
refusals in 5 of 20 runs were files inside the suite's own folder; one review was refused one helper 19 times in two
minutes while the project memory's outline told it to read that file by range. Anything inside the folder the stack
pack puts the suite in is the suite, whatever it is called.
"""
from __future__ import annotations

from typing import Any

#: The tools whose result shows a file's text.
READERS = frozenset({"read_file"})

REFUSED = (
    "Not read: `{path}` is the product's own code. This review judges the suite against the acceptance criteria and "
    "the specification, not against what is built so far - tests of what this sprint builds are expected to fail "
    "now. Read the tests, the criteria and the specification instead."
)


def _the_path(args: Any) -> str:
    if not isinstance(args, dict):
        return ""
    return str(args.get("file_path") or args.get("path") or "").strip().lstrip("/")


def _in_the_suite(path: str, repo_root: Any) -> bool:
    """Whether `path` is inside the acceptance suite's own folder (LF.1795)."""
    if not repo_root:
        return False
    try:
        from app.acceptance import suite

        where = suite.location(repo_root)
    except Exception:  # noqa: BLE001 - no suite known: decided by name, as before
        return False
    if not where or not where[1]:
        return False
    from app.agents.workspace_paths import the_same_place

    project, folder = (the_same_place(part).strip("/") for part in where)
    place = the_same_place(path).strip("/")
    # As the model may write it: from the workspace, or from the project directory the path rewrite prefixes.
    homes = {f"{project}/{folder}" if project else folder, folder}
    return any(place == home or place.startswith(home + "/") for home in homes if home)


def refused(tool: str, args: Any, repo_root: Any = None) -> str:
    """The refusal of this call, or "" when it reads no product code."""
    if tool == "run_terminal_command" and isinstance(args, dict):
        # A command that only reads a file is a read, whatever tool sends it (LF.1525).
        from app.agents.shell_reads import a_shell_read

        read = a_shell_read(args.get("command"), args.get("working_directory") or "")
        path = read.path if read is not None else ""
    elif tool not in READERS:
        return ""
    else:
        path = _the_path(args)
    if not path:
        return ""
    from app.analysis.file_kinds import classify_file

    if classify_file(path) != "application" or _in_the_suite(path, repo_root):
        return ""
    return REFUSED.format(path=path)


def build_middleware(repo_root: Any = None) -> Any:
    """The middleware that refuses a read of the product's own code; `repo_root` says where the suite is."""
    from langchain.agents.middleware import AgentMiddleware
    from langchain_core.messages import ToolMessage

    class ReadsOfTheProductMiddleware(AgentMiddleware):
        name = "ReadsOfTheProductMiddleware"

        def wrap_tool_call(self, request: Any, handler: Any) -> Any:
            call = getattr(request, "tool_call", None) or {}
            tool = str(call.get("name") or "")
            said = refused(tool, call.get("args") or {}, repo_root)
            if said:
                return ToolMessage(content=said, tool_call_id=str(call.get("id") or ""), name=tool, status="error")
            return handler(request)

    return ReadsOfTheProductMiddleware()


__all__ = ["READERS", "REFUSED", "build_middleware", "refused"]
