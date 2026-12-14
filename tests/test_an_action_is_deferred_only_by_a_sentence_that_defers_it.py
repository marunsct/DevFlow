"""A service's update route in a routing language with no brackets is its update, and a deferral is a sentence that
defers the action, not a line that names the action in one sentence and defers something else in another.

Measured on one run (a Sinatra service, hidden 9/9, its PUT working): the last-sprint check reported "This project's
own documents require that a user can `update` ... - and also defer it: decision_log.md: - **Why:** The specification
was revised once ...", and the run ended not deliverable. The product serves `put "/notes/:id" do`, which no form the
check knew of matched; and the "deferral" was one long decision-record line in which "update" stood in a quoted
out-of-scope list ("bulk create/update/delete") and "defers" in another sentence ("the brief defers it", of rate
limiting).
"""
from __future__ import annotations

import pytest

from app.analysis.integration_checks import _a_required_action_nothing_implements

INTAKE = """# Product Intake

## Evidence
- Evidence (brief, Requirements 1 + Acceptance Criteria): five operations (create, list, fetch by id, update, delete) and persistence across restart are required.
"""

# The run's decision record line, cut to the sentences that matter.
DECISION_LOG = """# Decision log

## DR-9: Is the specification ready?
- **Why:** The specification was revised once and not reviewed again: after one revision for 3 review finding(s), the workflow's checks still find 5 point(s) open. Open: [major] The specification adds a rate limit, soft delete, which the brief never names, in its own text - "rate limiting, CORS, TLS, container images or deployment files;"; "PATCH, bulk create/update/delete, note versioning or history, soft delete/undelete;". The specification says opposite things on "rate limiting": `deployment` says: No rate limiting, throttling or request counting is deployed — the brief defers it and no counter exists.

## DR-12: The sprint could not be finished: how does the run go on?
- **Options:** defer what fails and continue; stop the run
"""

SINATRA = """require "sinatra/base"

class NotesApp < Sinatra::Base
  post "/notes" do
    create_note(params)
  end

  get "/notes/:id" do
    fetch_note(params[:id])
  end

  put "/notes/:id" do
    replace_note(params[:id], payload)
  end

  delete "/notes/:id" do
    drop_note(params[:id])
  end
end
"""


def _a_run(tmp_path, code: str, name: str = "app.rb"):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "product_intake.md").write_text(INTAKE)
    (tmp_path / "docs" / "decision_log.md").write_text(DECISION_LOG)
    source = tmp_path / "notes-api" / name
    source.parent.mkdir()
    source.write_text(code)
    return _a_required_action_nothing_implements([source], tmp_path)


@pytest.mark.parametrize("code, name", [
    (SINATRA, "app.rb"),
    ('routing {\n    post("/notes") { create(call) }\n    put("/notes/{id}") { replace(call) }\n'
     '    delete("/notes/{id}") { drop(call) }\n}\n', "Routes.kt"),
], ids=["ruby-routing-words", "kotlin-routing-calls"])
def test_a_put_route_with_no_object_before_it_is_the_update(tmp_path, code, name):
    assert _a_run(tmp_path, code, name) == []


def test_a_line_that_defers_something_else_is_no_deferral_of_the_action(tmp_path):
    problems = _a_run(tmp_path, SINATRA.replace('put "/notes/:id" do', 'get "/notes" do'))
    assert len(problems) == 1 and "`update`" in problems[0]
    assert "defer it" not in problems[0]


def test_a_sentence_that_defers_the_action_is_still_its_deferral(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "product_intake.md").write_text(INTAKE)
    (tmp_path / "docs" / "decision_log.md").write_text(
        "# Decision log\n\n- **Decision:** Note update is deferred to the next release. Rate limits are not built.\n")
    source = tmp_path / "notes-api" / "app.rb"
    source.parent.mkdir()
    source.write_text(SINATRA.replace('put "/notes/:id" do', 'get "/notes" do'))
    problems = _a_required_action_nothing_implements([source], tmp_path)
    assert len(problems) == 1 and "also defer it" in problems[0] and "Note update is deferred" in problems[0]
