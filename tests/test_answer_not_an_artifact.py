"""A stage's structured response is not an artifact: a write of it is refused with what to do instead.

Measured on one run: `defect_fix_2_1` wrote `final_output.json` containing `{"changed_files": [], "decisions": [...]}`
- its own schema - five times in twenty seconds; answered "already contained exactly this content ... continue with
your response", it wrote it three more times, and only a refusal stopped it. Another run wrote a truncated 3,344-byte
answer that did not parse, was let through, wrote it four more times and died at 627 events. And `defect_fix_1_0`
wrote `structured_response.json` three times with `exitcode` where the schema has `exit_code`, so returning it would
have been refused too, and nothing said so.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest
from pydantic import BaseModel

from app.tools.agent_toolkit import build_artifact_write_tool, what_the_schema_would_refuse

# The real specialist schema, so the fixture cannot pass a case the production one would fail.
FIELDS = frozenset({"changed_files", "decisions", "tests", "blockers", "verification", "defects", "documentation",
                    "risks"})


@pytest.fixture
def write():
    return build_artifact_write_tool(tempfile.mkdtemp(), FIELDS)


def test_the_answer_written_as_a_file_is_refused_with_what_to_do_instead(write) -> None:
    result = write.invoke({"relative_path": "final_output.json",
                           "content": '{"changed_files": [], "decisions": ["could not run tests"]}'})

    assert "structured response" in result["error"]
    assert "Nothing was written" in result["error"]
    assert "Return your structured response now" in result["error"]


@pytest.mark.parametrize(("path", "content"), [
    pytest.param("simple-notes-app/result.json", '{"decisions": ["a"], "tests": ["b"]}', id="under any name"),
    pytest.param("docs/structured_response.json",
                 '{"changed_files":["app.js"],"decisions":["did a thing"],"tests":[],"verification":[{"command":'
                 '["node","--test"],"returncode":1,"stdout":"TAP version 13', id="truncated, so it does not parse"),
    pytest.param("p/out.json", '{"decisions":["it printed { oddly"],"tests":[]}', id="a brace inside a string"),
    pytest.param("p/out.json", '{"decisions":["he said \\\\"no\\\\" twice"],"tests":[]}', id="an escaped quote"),
])
def test_an_answer_is_recognised_whatever_its_name_or_shape(write, path, content) -> None:
    assert "structured response" in write.invoke({"relative_path": path, "content": content})["error"]


@pytest.mark.parametrize(("path", "content"), [
    pytest.param("p/package.json", '{"name": "app", "version": "1.0.0"}', id="no schema field"),
    pytest.param("p/data.json", '{"changed_files": []}', id="one schema field only"),
    pytest.param("p/fix.json", '{"changed_files": [], "decisions": [], "extra": 1}', id="a key outside the schema"),
    pytest.param("p/app.js", "const changed_files = [];\nconst decisions = [];\n", id="not JSON"),
    pytest.param("p/list.json", '["changed_files", "decisions"]', id="an array"),
    pytest.param("p/data.json", '{"data":[{"tests":1,"decisions":2}],"other":{"blockers":3}}', id="nested keys"),
])
def test_ordinary_files_are_written(write, path: str, content: str) -> None:
    result = write.invoke({"relative_path": path, "content": content})

    assert "error" not in result, result


def test_a_stage_with_no_schema_switches_the_check_off() -> None:
    unguarded = build_artifact_write_tool(tempfile.mkdtemp())

    result = unguarded.invoke({"relative_path": "out.json", "content": '{"changed_files": [], "decisions": []}'})

    assert "error" not in result


@pytest.mark.parametrize("role", ["backend", "testing"])
def test_every_writing_role_gets_the_check(tmp_path, role) -> None:
    from app.agents.specialists import create_specialist_agent

    agent = create_specialist_agent(role, model="gpt-4o-mini", repo_root=str(tmp_path))
    node = agent.nodes["tools"]
    write = (getattr(node, "bound", None) or node).tools_by_name["write_artifact"]

    result = write.invoke({"relative_path": "final_output.json",
                           "content": '{"changed_files": [], "decisions": ["could not run tests"]}'})

    assert "structured response" in str(result) and not (tmp_path / "final_output.json").exists()


class Run(BaseModel):
    command: list[str]
    exit_code: int


class Answer(BaseModel):
    changed_files: list[str]
    verification: list[Run]


NEAR_MISS = json.dumps({"changed_files": ["svc/main.py"], "verification": [{"command": ["pytest"], "exitcode": 0}]})


def test_the_objection_names_the_field_and_the_likely_misspelling() -> None:
    assert what_the_schema_would_refuse(NEAR_MISS, Answer) == (
        "verification.0.exit_code: Field required (you wrote `exitcode`)")


def test_a_valid_answer_or_no_schema_has_no_objection() -> None:
    valid = json.dumps({"changed_files": [], "verification": [{"command": ["pytest"], "exit_code": 0}]})
    assert what_the_schema_would_refuse(valid, Answer) == ""
    assert what_the_schema_would_refuse(NEAR_MISS, None) == ""


def test_the_refusal_of_an_answer_saved_as_a_file_carries_what_the_schema_would_reject(tmp_path: Path) -> None:
    tool = build_artifact_write_tool(str(tmp_path), frozenset(Answer.model_fields), Answer)

    result = tool.invoke({"relative_path": "structured_response.json", "content": NEAR_MISS})

    assert "Return your structured response now instead" in result["error"]
    assert "(you wrote `exitcode`)" in result["error"]
    assert not (tmp_path / "structured_response.json").exists()
