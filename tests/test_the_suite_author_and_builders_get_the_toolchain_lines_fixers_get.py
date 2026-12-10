"""The suite's author and the builders are told the toolchain and the set-up environment fixers are told (Fable review
2026-12-10, B6/B3).

Measured over 15 runs: 0 of 26 first requests of the suite's author carried the "Toolchain here:" / "Versions here:"
lines every fixer gets; it ran 77 commands finding out what was installed and made the virtual environment again 7
times, on a project the scaffold had set up and proven.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.acceptance import requests, suite
from app.stacks import contract, pack_named, stack_facts

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


@pytest.fixture
def set_up(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.setenv("STACK_FACTS", "on")
    monkeypatch.setenv("PACKAGE_LOOKUP_ENABLED", "true")
    contract.write(tmp_path, pack_named("python-http-api"), "svc", "Svc", "svc")
    sheet = tmp_path / ".harness" / "stack-facts.json"
    sheet.write_text(json.dumps({"toolchain": {"pypi": "Python 3.12.3"},
                                 "dependencies": [{"package": "fastapi", "version": "0.115.0"}]}), encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "acceptance_criteria.md").write_text("- AC-1: It answers its health check.\n")
    return tmp_path


def _the_author_s_request(root: Path) -> str:
    return requests.build_author_request(root, suite.criteria(root))["messages"][0]["content"]


def test_the_suite_author_is_told_the_toolchain_and_that_the_environment_is_set_up(set_up):
    said = _the_author_s_request(set_up)

    assert "Toolchain here: python 3.12.3" in said.replace("Python", "python")
    assert "Versions here: fastapi 0.115.0" in said
    environment = next(line for line in said.splitlines() if line.startswith("The project's environment is set up"))
    assert ".venv/bin/python -m pytest" in environment and "nothing needs installing" in environment
    assert not BANNED.search(environment)


def test_a_builder_s_request_carries_the_same_lines(set_up):
    request = {"messages": [{"role": "user", "content": "Build the health check."}]}

    said = stack_facts.with_the_writer_s_lines(request, set_up)["messages"][-1]["content"]

    assert said.startswith("Build the health check.")
    assert "The project's environment is set up" in said and "Versions here: fastapi 0.115.0" in said


def test_a_project_no_scaffold_set_up_is_not_told_its_environment_is_set_up(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "acceptance_criteria.md").write_text("- AC-1: It answers its health check.\n")

    assert "environment is set up" not in _the_author_s_request(tmp_path)
