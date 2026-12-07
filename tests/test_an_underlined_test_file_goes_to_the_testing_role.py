"""A language-service finding in a test file is the testing role's to fix, not the first builder's.

Measured on one run: `tests/test_main.py` named a function the module does not have; the defect's owner was chosen
with no file at all - the first role in the plan that is not testing - so two backend fixers in a row were sent a
unit test's fault and each left it "still reported".
"""
from types import SimpleNamespace

import pytest

from app.graph import engineering


def _state():
    plan = SimpleNamespace(delegated_tasks=[SimpleNamespace(title="API routes", specialist_role="backend"),
                                            SimpleNamespace(title="Unit tests", specialist_role="testing")])
    return {"milestone_plan": plan, "sprint_plan": plan}


@pytest.mark.parametrize(("path", "owner"), [
    ("tasks-api/tests/test_main.py", "testing"),
    ("tasks-api/tasks_api/main.py", "backend"),
], ids=["a test file", "a product file"])
def test_a_file_s_finding_goes_to_the_role_that_owns_its_kind(path, owner):
    assert engineering.owner_of_the_file(_state(), path) == owner


def test_the_gate_gives_a_test_file_s_finding_to_testing(tmp_path, monkeypatch):
    """Through the gate, with the language service (Pyright, an outside process) answering for the test file."""
    from app.analysis import language_service as service

    test_file = tmp_path / "tasks-api" / "tests" / "test_main.py"
    test_file.parent.mkdir(parents=True)
    test_file.write_text("from tasks_api.main import create_task\n")
    monkeypatch.setattr(engineering.ci, "changed_since", lambda root, since: ["tasks-api/tests/test_main.py"])
    monkeypatch.setattr("app.tools.repository.pinned_project_directory", lambda root: "tasks-api")
    monkeypatch.setattr(service, "underlined", lambda *a, **k: service.Underlined())
    monkeypatch.setattr(service, "_pyright_diagnostics", lambda project: [
        {"file": str(test_file), "rule": "reportAttributeAccessIssue", "severity": "error",
         "message": '"create_task" is unknown import symbol', "range": {"start": {"line": 0}}}], raising=False)

    [defect] = engineering.underlined_in_the_batch(_state(), str(tmp_path), "base")

    assert defect.affected_files == ["tasks-api/tests/test_main.py"] and defect.owner == "testing"
