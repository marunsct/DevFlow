"""A fixer asked for a unit test that notices a deliberate change adds one beside the others (LF.1902).

Measured on one run: each request for a unit test that notices a deliberate change was answered by writing the spec
file whole; the earlier unit tests in it were rewritten, then failed as regressions, and the sprint was planned again
three times (55 minutes became 159). Such a write, and a delete of the file, are refused while the finding's fix runs.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import mutation_guided
from app.graph import defect_fix_modes
from app.observability import transcript
from app.sprint import RemediationCycle
from app.tools import added_tests_only
from app.tools.repository import RepositoryToolError, delete_approved_artifact, write_approved_artifact

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
RUN, STAGE = "run-1", "defect_fix_2_0"
SPEC = "notes/spec/app_spec.rb"
PASSING = """require_relative '../app'

describe 'Notes API' do
  it 'creates a note' do
    post '/notes', { title: 'a' }.to_json
    expect(last_response.status).to eq(201)
  end

  it 'lists notes' do
    get '/notes'
    expect(last_response.status).to eq(200)
  end

  it 'refuses an empty title' do
    post '/notes', { title: '' }.to_json
    expect(last_response.status).to eq(422)
  end
end
"""
ADDED = PASSING.rstrip().removesuffix("end") + """
  it 'answers 404 for a note that does not exist' do
    get '/notes/999'
    expect(last_response.status).to eq(404)
  end
end
"""
REWRITTEN = """require_relative '../app'

RSpec.describe 'Notes' do
  let(:app) { App.new }

  it 'answers 404 for a missing note' do
    get '/notes/999'
    expect(last_response.status).to eq(404)
  end

  it 'creates' do
    post '/notes', '{"title":"a"}'
    expect(last_response.status).to be(201)
  end
end
"""


@pytest.fixture(autouse=True)
def _nothing_is_held_between_tests():
    yield
    added_tests_only.release(RUN, STAGE)


def _a_finding() -> object:
    return mutation_guided.defect({"file": "notes/lib/store.rb", "line": 12, "column": 8, "original": "nil?",
                                   "replacement": "empty?", "text": "return 404 if note.nil?"})


def _a_unit_test_failure() -> object:
    from app.sprint import Defect

    return Defect(description="The unit tests fail. spec/app_spec.rb: expected 201", severity="major",
                  reproduction_steps="Run the unit tests.", expected_behavior="They pass.",
                  actual_behavior="One fails.", owner="backend")


def _fixing(monkeypatch, root: Path, defect: object) -> None:
    (root / SPEC).parent.mkdir(parents=True, exist_ok=True)
    (root / SPEC).write_text(PASSING, encoding="utf-8")
    monkeypatch.setattr(transcript, "_stage_from_config", lambda fallback: STAGE)
    monkeypatch.setattr(transcript, "_run_id_from_config", lambda: RUN)
    state = {"repository": SimpleNamespace(root_path=str(root)), "test_round": 2, "current_sprint_index": 0}
    defect_fix_modes.begin(state, {"configurable": {"app_run_id": RUN}},
                           RemediationCycle(sprint_goal="g", defects=[defect]), 0, STAGE)


def test_rewriting_the_spec_file_whole_is_refused_and_says_why(tmp_path, monkeypatch):
    _fixing(monkeypatch, tmp_path, _a_finding())

    with pytest.raises(RepositoryToolError) as refused:
        write_approved_artifact(str(tmp_path), SPEC, REWRITTEN)

    assert added_tests_only.MARK in str(refused.value) and "Nothing was written." in str(refused.value)
    assert (tmp_path / SPEC).read_text() == PASSING


def test_adding_a_test_beside_the_others_is_written(tmp_path, monkeypatch):
    _fixing(monkeypatch, tmp_path, _a_finding())

    write_approved_artifact(str(tmp_path), SPEC, ADDED)

    assert "answers 404 for a note that does not exist" in (tmp_path / SPEC).read_text()


def test_deleting_the_spec_file_is_refused(tmp_path, monkeypatch):
    _fixing(monkeypatch, tmp_path, _a_finding())

    with pytest.raises(RepositoryToolError) as refused:
        delete_approved_artifact(str(tmp_path), SPEC)

    assert added_tests_only.MARK in str(refused.value) and "Nothing was deleted." in str(refused.value)
    assert (tmp_path / SPEC).is_file()


def test_another_fix_or_once_the_stage_ends_writes_as_before(tmp_path, monkeypatch):
    _fixing(monkeypatch, tmp_path, _a_unit_test_failure())
    write_approved_artifact(str(tmp_path), SPEC, REWRITTEN)
    assert (tmp_path / SPEC).read_text() == REWRITTEN

    _fixing(monkeypatch, tmp_path, _a_finding())
    defect_fix_modes.end({"configurable": {"app_run_id": RUN}}, STAGE)
    write_approved_artifact(str(tmp_path), SPEC, REWRITTEN)
    assert (tmp_path / SPEC).read_text() == REWRITTEN


def test_a_small_correction_a_short_file_and_a_product_file_are_not_rewrites():
    one_line_changed = PASSING.replace("eq(422)", "eq(400)")
    assert added_tests_only.judged(".", SPEC, PASSING, one_line_changed) is None
    assert added_tests_only.judged(".", "notes/spec/tiny_spec.rb", "it 'x' do\nend\n", "") is None
    assert added_tests_only.judged(".", "notes/lib/store.rb", PASSING, REWRITTEN) is None
    assert added_tests_only.judged(".", SPEC, PASSING, REWRITTEN) is not None


def test_the_writer_is_told_to_add_and_neither_text_uses_the_banned_words():
    told = mutation_guided.what_settles_it(_a_finding())
    refused = added_tests_only.judged(".", SPEC, PASSING, REWRITTEN)

    assert mutation_guided.ADD_BESIDE_THE_OTHERS in told and "Add or strengthen" not in told
    assert not BANNED.search(told.split("--- What settles this finding ---")[1])
    assert not BANNED.search(refused)
