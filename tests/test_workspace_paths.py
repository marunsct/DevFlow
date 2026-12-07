"""The host workspace path and `/` name the same place.

Prompts hand agents `repository.root_path` - the real host path - while the
agent filesystem is rooted at the workspace in virtual mode, so `/` is the
workspace. An agent that believes the prompt asks for
`/app/data/workspaces/<run>/todo-app/package.json` and is told the file does
not exist, which it cannot distinguish from a genuinely missing file.

Measured on one run: seven `read_file` calls and one `ls` failed this way,
all for files that existed, and the same path was retried three times in a row.
"""

from __future__ import annotations

import pytest

from app.agents.workspace_paths import (
    rewrite_tool_arguments,
    without_an_invented_root,
    workspace_relative,
)

ROOT = "/app/data/workspaces/notes-the-run"


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (f"{ROOT}/todo-app/package.json", "/todo-app/package.json"),
        (f"{ROOT}/docs/spec.md", "/docs/spec.md"),
        (ROOT, "/"),
        (f"{ROOT}/", "/"),
    ],
)
def test_a_host_path_is_read_as_the_workspace_root(given, expected):
    assert workspace_relative(given, ROOT) == expected


@pytest.mark.parametrize(
    "already_relative",
    ["/todo-app/package.json", "/docs/spec.md", "todo-app/package.json", "/"],
)
def test_a_root_relative_path_is_left_alone(already_relative):
    assert workspace_relative(already_relative, ROOT) == already_relative


def test_a_path_that_merely_shares_a_prefix_is_left_alone():
    """`/app/data/workspaces/notes-the-run-other` is a different workspace."""
    other = f"{ROOT}-other/package.json"

    assert workspace_relative(other, ROOT) == other


def test_the_path_argument_is_rewritten_per_tool():
    assert rewrite_tool_arguments(
        "read_file", {"file_path": f"{ROOT}/todo-app/x.js", "limit": 20}, ROOT
    ) == {"file_path": "/todo-app/x.js", "limit": 20}

    assert rewrite_tool_arguments("ls", {"path": ROOT}, ROOT) == {"path": "/"}


@pytest.mark.parametrize(("tool", "arguments"), [
    ("run_terminal_command", {"command": ["npm", "test"]}),
    ("read_file", {"file_path": "/todo-app/x.js", "limit": 50}),
    ("ls", {"path": "/already/fine"}),
], ids=["no-path-argument", "read-with-a-window", "ls"])
def test_a_call_with_nothing_to_normalise_returns_the_same_object(tool, arguments):
    """Identity is how the middleware decides whether to override the call."""
    assert rewrite_tool_arguments(tool, arguments, ROOT) is arguments


# --- the read window ------------------------------------------------------


@pytest.mark.parametrize(("given", "sent"), [
    ({"file_path": "/app.js"}, {"file_path": "/app.js", "limit": 400}),
    # An agent already on page two is the one paging costs most.
    ({"file_path": "/app.js", "offset": 100}, {"file_path": "/app.js", "offset": 100, "limit": 400}),
    # Both normalisations share one function; neither may shadow the other.
    ({"file_path": "/ws/app.js"}, {"file_path": "/app.js", "limit": 400}),
    # 46 calls in that run set their own limit; reading more than the model wanted is the opposite of the point.
    ({"file_path": "/app.js", "limit": 30}, {"file_path": "/app.js", "limit": 30}),
], ids=["no-window", "paging", "with-a-host-path", "own-window"])
def test_a_read_with_no_window_gets_a_useful_one(given, sent):
    """`read_file`'s own default is 100 lines, less than half what the
    tool-result budget affords. Measured on one run: 148 of 257 read calls
    carried an explicit offset - they were paging, not sampling, and
    `tests.test.js` alone was paged 57 times."""
    assert rewrite_tool_arguments("read_file", given, "/ws") == sent


@pytest.mark.parametrize(("tool", "arguments"), [
    ("ls", {"path": "/"}),
    ("grep", {"path": "/", "pattern": "x"}),
    ("glob", {"pattern": "*.js", "path": "/"}),
])
def test_no_other_tool_gains_a_window_or_an_output_mode(tool, arguments):
    rewritten = rewrite_tool_arguments(tool, arguments, "/ws")

    assert "limit" not in rewritten
    assert tool == "grep" or "output_mode" not in rewritten


# --- a root the model invented ------------------------------------------


def test_an_invented_workspace_root_is_stripped(tmp_path) -> None:
    """Measured on one run, on North-Mini-Code-1.0.

    16 `read_file` calls for `/workspace/docs/technical_specification.md` and
    two `ls` of `/workspace` - 18 of that run's 33 tool failures, every one for
    a file that existed one level down. The brief says "The workspace is rooted
    at '/'" and the "there is a file of that name at ..." hint fired on every
    one of them; the model asked again regardless.
    """
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/spec.md").write_text("x", encoding="utf-8")

    rewritten = rewrite_tool_arguments(
        "read_file", {"file_path": "/workspace/docs/spec.md", "limit": 400}, str(tmp_path)
    )

    assert rewritten["file_path"] == "/docs/spec.md"


def test_a_real_directory_of_that_name_is_left_alone(tmp_path) -> None:
    """The reason this resolves against the disk instead of matching a list of
    known prefixes: a workspace may genuinely contain `workspace/`."""
    (tmp_path / "workspace/docs").mkdir(parents=True)
    (tmp_path / "workspace/docs/real.md").write_text("y", encoding="utf-8")

    path = "/workspace/docs/real.md"
    assert without_an_invented_root(path, str(tmp_path)) == path


def test_a_genuinely_missing_file_still_fails_as_one(tmp_path) -> None:
    """Rewriting only ever turns a failing path into a working one. A path that
    is wrong in some other way must still be reported wrong."""
    (tmp_path / "docs").mkdir()

    assert without_an_invented_root("/docs/missing.md", str(tmp_path)) == "/docs/missing.md"
    assert without_an_invented_root("/nope/deep/gone.md", str(tmp_path)) == "/nope/deep/gone.md"


def test_a_single_segment_is_not_collapsed_to_the_root(tmp_path) -> None:
    """`ls /nowhere` must not quietly become `ls /`.

    The listing tools already answer a bad path with "there is a directory of
    that name at ...", which is worth more than silently showing the root.
    """
    assert without_an_invented_root("/workspace", str(tmp_path)) == "/workspace"


# --- what a search answers with ------------------------------------------


def test_a_search_with_no_mode_answers_with_the_matching_lines():
    """Left to the tool's default, a search of one file answered with that
    file's name and nothing else - 28 of 36 searches over twelve runs."""
    arguments = rewrite_tool_arguments(
        "grep", {"pattern": "required", "path": "/docs/spec.md"}, "/ws"
    )

    assert arguments["output_mode"] == "content"
    assert arguments["pattern"] == "required"


@pytest.mark.parametrize("asked_for", ["files_with_matches", "count", "content"])
def test_a_mode_the_model_asked_for_is_kept(asked_for):
    arguments = {"pattern": "x", "path": "/", "output_mode": asked_for}

    assert rewrite_tool_arguments("grep", arguments, "/ws") is arguments


def test_the_default_mode_carries_what_matched(tmp_path) -> None:
    """The mode the rewrite picks is one the real backend renders with the
    line and its text, not the file name alone."""
    pytest.importorskip("deepagents")
    from deepagents.backends import FilesystemBackend
    from deepagents.backends.utils import format_grep_matches

    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "spec.md").write_text("# Spec\nThe title field is required.\n")
    arguments = rewrite_tool_arguments(
        "grep", {"pattern": "required", "path": "/docs/spec.md"}, str(tmp_path)
    )

    found = FilesystemBackend(root_dir=str(tmp_path), virtual_mode=True).grep(
        arguments["pattern"], arguments["path"]
    )
    answer = format_grep_matches(found.matches, arguments["output_mode"])

    assert "2: The title field is required." in answer
    assert "/docs/spec.md" in answer


# --- a file name searched for by part of it -----------------------------


@pytest.mark.parametrize(
    ("given", "searched"),
    [
        ("taskStore", "**/*taskStore*"),
        (".js", "**/*.js*"),
        ("index.html", "**/*index.html*"),
        ("  playwright ", "**/*playwright*"),
    ],
)
def test_a_bare_fragment_is_searched_as_part_of_a_name(given, searched):
    """36 of 71 `glob` calls over twenty runs were a fragment with no
    wildcard; 34 found nothing, `.js` among them in a project of `.js` files."""
    arguments = rewrite_tool_arguments("glob", {"pattern": given, "path": "/"}, "/ws")

    assert arguments["pattern"] == searched


@pytest.mark.parametrize("pattern", ["**/*.js", "*.md", "src/?.py", "[ab].txt", "docs/spec.md", ""])
def test_a_real_pattern_or_a_path_is_left_to_mean_what_it_says(pattern):
    arguments = {"pattern": pattern, "path": "/"}

    assert rewrite_tool_arguments("glob", arguments, "/ws") is arguments


def test_the_rewritten_fragment_finds_the_file_it_names(tmp_path) -> None:
    """Against the real backend: the fragment as written finds nothing, the
    rewrite finds the file the model was looking for."""
    pytest.importorskip("deepagents")
    from deepagents.backends import FilesystemBackend

    (tmp_path / "app" / "modules").mkdir(parents=True)
    (tmp_path / "app" / "tests").mkdir()
    (tmp_path / "app" / "modules" / "taskStore.js").write_text("x")
    (tmp_path / "app" / "tests" / "store.test.js").write_text("x")
    backend = FilesystemBackend(root_dir=str(tmp_path), virtual_mode=True)

    def found(pattern: str) -> list[str]:
        return [match["path"] for match in backend.glob(pattern, "/").matches]

    assert found("taskStore") == []
    assert found(rewrite_tool_arguments("glob", {"pattern": "taskStore"}, str(tmp_path))["pattern"]) == [
        "/app/modules/taskStore.js"
    ]
    assert found(rewrite_tool_arguments("glob", {"pattern": ".test"}, str(tmp_path))["pattern"]) == [
        "/app/tests/store.test.js"
    ]


class _Request:
    def __init__(self, name: str, args: dict) -> None:
        self.tool_call = {"name": name, "args": args, "id": "call-1"}

    def override(self, tool_call: dict) -> "_Request":
        return _Request(tool_call["name"], tool_call["args"])


def _answer(content: str):
    from langchain_core.messages import ToolMessage

    return ToolMessage(content=content, name="glob", tool_call_id="call-1")


def test_an_empty_name_search_says_what_glob_cannot_find():
    """The rest were a directory name or words from inside a file, which no
    file name contains however the pattern is written: the answer says which
    tool finds those instead of only "No files found"."""
    from app.agents.workspace_paths import build_workspace_path_middleware

    middleware = build_workspace_path_middleware("/ws")
    seen: list[dict] = []

    def handler(request):
        seen.append(request.tool_call["args"])
        return _answer("No files found")

    result = middleware.wrap_tool_call(_Request("glob", {"pattern": "addTask", "path": "app"}), handler)

    assert seen == [{"pattern": "**/*addTask*", "path": "app"}]
    assert "No file in 'app' has a name containing 'addTask'" in result.content
    assert "`ls`" in result.content and "`grep`" in result.content


def test_a_name_search_that_found_something_is_untouched():
    from app.agents.workspace_paths import build_workspace_path_middleware

    middleware = build_workspace_path_middleware("/ws")
    answer = _answer("/app/modules/taskStore.js")

    result = middleware.wrap_tool_call(_Request("glob", {"pattern": "taskStore"}), lambda _: answer)

    assert result is answer


def test_an_empty_answer_to_a_real_pattern_is_untouched():
    """A wildcard pattern that matched nothing means what it says."""
    from app.agents.workspace_paths import build_workspace_path_middleware

    middleware = build_workspace_path_middleware("/ws")
    answer = _answer("No files found")

    result = middleware.wrap_tool_call(_Request("glob", {"pattern": "**/*.py"}), lambda _: answer)

    assert result is answer
