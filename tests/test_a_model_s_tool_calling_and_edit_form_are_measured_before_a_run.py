"""A model's tool calling and its better edit form are measured before a run: being served is not being fit.

A 1-bit build model passed the readiness check and then called tools that
did not exist and repeated one query 27 times.

A model's preference between whole-file writes and edits follows what was measured (Initiative BH): Aider measured
whole-file replies 100% well formed against 92-95% for diffs on a large Qwen; this harness's own `replace_lines`
failed 40-68% of the time. The fitness probe measures both for the served model and keeps the rates; the preference
is read from them, never assumed.
"""

from __future__ import annotations

from types import SimpleNamespace

from langchain_core.messages import AIMessage

from app.models import fitness, registry


class _Model:
    def __init__(self, answer):
        self.answer = answer

    def bind_tools(self, tools):
        assert {t["function"]["name"] for t in tools} >= {"read_file", "ls", "grep"}
        return self

    def invoke(self, messages):
        return self.answer(str(messages[-1].content))


def _right(request):
    meant = {"Read": ("read_file", {"file_path": "docs/plan.md"}),
             "List": ("ls", {"path": "src"}),
             "Find": ("grep", {"pattern": "createStore"}),
             "Write": ("write_file", {"file_path": "notes/hi.txt", "content": "hello"}),
             "Run": ("run_terminal_command", {"command": ["npm", "test"], "working_directory": "app"})}
    name, args = meant[request.split()[0]]
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": "c"}])


def test_a_model_that_calls_the_right_tools_is_fit():
    result = fitness.probe(_Model(_right))
    assert (result.passed, result.verdict) == (5, "fit")


def test_a_model_that_invents_names_and_shell_strings_is_not():
    def wrong(request):
        if request.startswith("Read"):
            return AIMessage(content="", tool_calls=[{"name": "Read", "args": {"file_path": "docs/plan.md"}, "id": "c"}])
        if request.startswith("Run"):
            return AIMessage(content="", tool_calls=[{"name": "run_terminal_command", "args": {"command": "cd app && npm test"}, "id": "c"}])
        if request.startswith("Find"):
            return AIMessage(content="I would search for it.")
        return _right(request)

    result = fitness.probe(_Model(wrong))
    assert (result.passed, result.verdict) == (2, "unfit")
    assert any("Read(" in miss for miss in result.misses) and any("no tool call" in miss for miss in result.misses)
    assert "quantisation" in result.advice()


def test_the_edit_preference_follows_the_measurement(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert registry.edit_preference("m-1") == ""

    registry.record_edit_rates("m-1", {"whole": 1.0, "edit": 0.67})
    assert registry.edit_preference("m-1") == "whole"
    registry.record_edit_rates("m-1", {"whole": 1.0, "edit": 1.0})
    assert registry.edit_preference("m-1") == "edit"
    assert "prefer edits" in registry.describe("m-1")


class _Edits_half_the_time:
    """Writes whole files well, and edits with a passage that is not in the file half the time."""

    def __init__(self):
        self.mode, self.asked = "", 0

    def bind_tools(self, tools):
        self.mode = tools[0]["function"]["name"]
        return self

    def invoke(self, messages):
        self.asked += 1
        text = messages[-1].content
        path = text.split("The file ", 1)[1].split(" holds", 1)[0]
        before = text.split("```\n", 1)[1].split("```", 1)[0]
        wanted = next(w for p, b, c, w in fitness.EDIT_SAMPLES if p == path)
        first = before.splitlines()[0]
        if self.mode == "write_file":
            args = {"file_path": path, "content": before + wanted + "\n"}
        elif self.asked % 2:
            args = {"file_path": path, "find": first, "replace": first + "\n" + wanted}
        else:
            args = {"file_path": path, "find": "not in the file", "replace": wanted}
        return SimpleNamespace(tool_calls=[{"name": self.mode, "args": args}])


def test_the_probe_measures_both_edit_forms():
    rates = fitness.edit_probe(_Edits_half_the_time())

    assert rates["whole"] == 1.0
    assert 0.3 <= rates["edit"] <= 0.7
