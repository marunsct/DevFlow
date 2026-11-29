"""The call that chooses a reading stage's lines sees the code that is in no definition (LF.1721).

Measured on a C# service: its `Program.cs` was 135 lines, the first 130 the service's startup and its routes written
as calls (`app.MapPost("/notes", ...)`), which no pattern reads as a definition, then two request records and the
entry class. The outline the choosing call is given showed only lines 131-135, so it chose 131-135, twice; the
re-planning lead's memory held those five lines, and the lead read the file whole at the start of each of its three
conversations (and after each of its four summaries).
"""
from __future__ import annotations

import json
import re

import pytest
from langchain_core.messages import AIMessage

from app.agents import project_memory, ranges_chosen_first

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

CSHARP_ROUTES = "\n".join(
    ["using System.Text.Json;", "", "var builder = WebApplication.CreateBuilder(args);", "var app = builder.Build();", ""]
    + [line for n in range(1, 21) for line in (
        f'app.MapPost("/notes/{n}", async (CreateNoteRequest request, INoteStore store) =>', "{",
        "    if (string.IsNullOrWhiteSpace(request.Title)) return Results.BadRequest();",
        f"    return Results.Created($\"/notes/{n}\", await store.CreateAsync(request.Title));", "});", "")]
    + ["app.Run();", "", "public record CreateNoteRequest(string? Title, string? Body);", "",
       "public partial class Program { }"]) + "\n"
JS_ROUTES = "\n".join(
    ["const express = require('express');", "const app = express();", "app.use(express.json());", ""]
    + [line for n in range(1, 16) for line in (
        f"app.post('/items/{n}', (req, res) => {{", "  if (!req.body.title) return res.status(400).end();",
        f"  res.status(201).json(store.add({n}, req.body));", "});", "")]
    + ["function listen(port) {", "  return app.listen(port);", "}", "", "module.exports = { app, listen };"]) + "\n"
DEFINED = "\n".join(f"def handler_{n}(request):\n    return request.reply({n})\n" for n in range(1, 30))


class TheModel:
    """The model server: answers one range, and keeps what it was asked."""

    def __init__(self) -> None:
        self.asked: list[str] = []

    def invoke(self, messages, **kwargs):
        self.asked.append(messages[-1].content)
        return AIMessage(content=json.dumps({"ranges": []}))


@pytest.fixture
def project(monkeypatch, tmp_path):
    """A product past the memory's room: a long specification beside the code."""
    monkeypatch.setenv("RANGES_CHOSEN_BEFORE_A_READING_STAGE", "on")
    monkeypatch.setenv("MODEL_CONTEXT_WINDOW", "32000")
    ranges_chosen_first.forget()
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text("# Spec\n" + "The service keeps notes.\n" * 2_000)
    (tmp_path / "svc").mkdir()
    (tmp_path / ".project-directory").write_text("svc")
    yield tmp_path
    ranges_chosen_first.forget()


def _asked(root, name: str, text: str) -> str:
    (root / "svc" / name).write_text(text)
    model = TheModel()
    files = project_memory.current(root)
    ranges_chosen_first.chosen(root, model, "Plan the fix: invalid titles are stored.", "technical_lead", files,
                               project_memory.budget_for(model))
    [asked] = model.asked
    return asked


def _entries(asked: str, name: str) -> list[tuple[int, int]]:
    block = asked.split(f"svc/{name} (", 1)[1].split("\nsvc/", 1)[0].split("\n\n", 1)[0]
    return [(int(a), int(b)) for a, b in re.findall(r"^\s+(\d+)-(\d+)\s", block, re.M)]


@pytest.mark.parametrize("name, text, a_route", [("Program.cs", CSHARP_ROUTES, 6), ("server.js", JS_ROUTES, 5)],
                         ids=["a C# service", "a JavaScript service"])
def test_the_routes_written_as_calls_are_in_the_outline_the_lines_are_chosen_from(project, name, text, a_route):
    asked = _asked(project, name, text)

    assert any(a <= a_route <= b for a, b in _entries(asked, name)), (
        "the outline the lines are chosen from shows no line of the routes")


def test_a_file_whose_code_is_all_in_definitions_is_outlined_as_before(project):
    asked = _asked(project, "handlers.py", DEFINED)

    assert len(_entries(asked, "handlers.py")) == 29


def test_how_the_outline_names_code_outside_definitions_uses_none_of_the_banned_words(project):
    asked = _asked(project, "Program.cs", CSHARP_ROUTES)

    [said] = [line for line in asked.splitlines() if "no definition" in line]
    assert not BANNED.search(said)
