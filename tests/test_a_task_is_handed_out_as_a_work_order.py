"""A task is a work order a developer new to the codebase can follow.

The operator's plan: "a technical lead will create a detailed technical
specification that will be easy to follow for the new developer". Each task
carries its files, interfaces, steps, edge cases, test cases, verification and
what is out of scope; a plan missing what can be checked without judgement is
sent back once before anyone is dispatched; and the testing task is given the
other tasks' contracts, so tests are written against the plan, not after it.
"""
from __future__ import annotations

from typing import Any

import pytest

from app.agents.specialists import build_specialist_task_request
from app.agents.technical_lead import MilestonePlanOutput, SpecialistTask, build_milestone_planning_request
from app.analysis.work_orders import (
    brief_for,
    contract_for_testing,
    readiness_problems,
    with_borrowed_files_noted,
    with_paths_inside_the_project,
    with_test_cases_from_its_criteria,
)
from app.graph.workflow import _the_better_plan, start_workflow
from test_graph_routing import (  # noqa: F401 - `agents` is a fixture
    ScriptedAgents,
    _approved_review,
    _document,
    _graph,
    _milestone_review,
    _repository,
    _script_through_architecture,
    _security_review,
    _specialist,
    _sprint_plan,
    agents,
    responds_with,
)


def _order(role: str = "backend", **fields: Any) -> SpecialistTask:
    base = dict(
        specialist_role=role,
        title=f"{role} work",
        task_description=f"Do the {role} work.",
        acceptance_criteria=["works"],
        files=[f"app/{role}.src"],
        interfaces=[f"do_{role}(x) -> y"],
        steps=["one", "two"],
        edge_cases=["empty x -> refused"],
        test_cases=[f"Given x, when do_{role}, then y"],
        verification=["npm test"],
        out_of_scope=["anything else"],
    )
    base.update(fields)
    return SpecialistTask(**base)


def _plan(*tasks: SpecialistTask) -> MilestonePlanOutput:
    return MilestonePlanOutput(selected_sprint_goal="goal", delegated_tasks=list(tasks))


@pytest.fixture
def enforced(monkeypatch):
    monkeypatch.setenv("WORKFLOW_WORK_ORDER_READINESS", "on")


@pytest.fixture
def project(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "package.json").write_text("{}", encoding="utf-8")
    (tmp_path / ".project-directory").write_text("app", encoding="utf-8")
    return tmp_path


TESTING = _order("testing", files=["app/t.src"])


# --- the definition of ready ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("plan", [
    _plan(_order("backend"), _order("testing", test_cases=[])),
    _plan(_order("documentation", files=[], test_cases=[], verification=[])),  # documentation needs no files or cases
    # A manifest-only work order has nothing to test.
    _plan(_order("backend", files=["app/package.json"], test_cases=[], acceptance_criteria=[]), TESTING),
    # Paths the way the project sees them: a lead naming `src/app.js` means the project's.
    _plan(_order("backend", files=["src/app.js"]), _order("testing", files=["tests/a.test.js"])),
    # A code work order with no cases takes its criteria.
    with_test_cases_from_its_criteria(_plan(_order("backend", files=["app/x.src"], test_cases=[]), TESTING)),
], ids=["complete", "documentation", "manifest-only", "paths-inside-the-project", "cases-from-criteria"])
def test_a_ready_plan_has_no_problems(enforced, project, plan):
    """Paths are read inside the project first, as the workflow does; the other plans' paths already are."""
    assert readiness_problems(with_paths_inside_the_project(plan, project), project) == []


@pytest.mark.parametrize(("plan", "says"), [
    (_plan(_order("backend", files=[]), _order("testing")), ["names no `files`"]),
    (_plan(_order("backend", files=["other/x.src", "docs/notes.md"]), _order("testing")),
     ["outside the project directory 'app/'", "inside docs/"]),
    (_plan(_order("backend", test_cases=[]), _order("testing")), ["no `test_cases`"]),
    # With no criteria either, the cases cannot be taken from them.
    (with_test_cases_from_its_criteria(_plan(_order("backend", files=["app/x.src"], test_cases=[],
                                                    acceptance_criteria=[]), TESTING)), ["no `test_cases`"]),
    # A work order that writes product code beside a manifest still needs them.
    (_plan(_order("backend", files=["app/package.json", "app/cart.js"], test_cases=[], acceptance_criteria=[]), TESTING),
     ["no `test_cases`"]),
    (_plan(_order("backend")), ["No `testing` work order"]),
    (_plan(_order("backend", verification=["npx playwright install --with-deps"]), _order("testing")),
     ["`verification`", "will not run as written"]),
    # Measured on one run: the lead answered from the recovery call with no work orders and a blocker, and the sprint
    # went straight to a test round and two reviews of work nobody had been given.
    (_plan(), ["hands out no work orders"]),
], ids=["no-files", "outside-the-project", "no-test-cases", "no-criteria-either", "product-code-beside-a-manifest",
        "no-testing-work-order", "refused-verification", "no-work-orders"])
def test_an_unready_plan_is_told_what_is_missing(enforced, project, plan, says):
    problems = readiness_problems(plan, project)

    for words in says:
        assert any(words in p for p in problems), (words, problems)


@pytest.mark.parametrize("plan", [_plan(_order("backend", files=[])), _plan()], ids=["no-files", "no-work-orders"])
def test_it_can_be_switched_off(monkeypatch, project, plan):
    monkeypatch.setenv("WORKFLOW_WORK_ORDER_READINESS", "off")
    assert readiness_problems(plan, project) == []


# --- what each stage is given ---------------------------------------------------------------------------------------

def test_the_specialist_sees_its_whole_work_order(project):
    task = _order("backend")
    text = build_specialist_task_request(
        task.task_description, task.acceptance_criteria, str(project), work_order=task
    )["messages"][0]["content"]
    for heading in ("Files you own in this task", "Interfaces to implement or call",
                    "--- Steps ---", "Edge cases and the rule for each",
                    "Test cases your work will be checked against", "Verify with",
                    "Out of scope - do not change"):
        assert heading in text, heading
    assert "1. one\n2. two" in text


def test_the_testing_task_gets_the_other_tasks_contract():
    code, testing = _order("backend"), _order("testing", test_cases=[])
    text = contract_for_testing(testing, [code, testing])
    assert "do_backend(x) -> y" in text
    assert "Given x, when do_backend, then y" in text
    assert contract_for_testing(code, [code, testing]) == ""


def test_what_several_work_orders_promise_is_given_once():
    """Measured: one order split into eleven parts carried every case in each part, and the contract of one testing
    order took about 380,000 characters, more than its stage's window leaves."""
    shared = [f"id: AC-{n}; criterion: the rule {n}; tests: [...]" for n in range(1, 30)]
    parts = [_order("backend", test_cases=shared, interfaces=[f"part_{n}() -> int"]) for n in range(11)]
    testing = _order("testing", test_cases=[])

    text = contract_for_testing(testing, [*parts, testing])

    assert [text.count(case) for case in shared] == [1] * 29
    assert all(f"part_{n}() -> int" in text for n in range(11))
    assert text.count("29 given above with an earlier work order") == 10


def test_an_empty_work_order_adds_nothing():
    assert brief_for(SpecialistTask(specialist_role="backend", task_description="Do it.")) == ""


def test_the_contracts_carry_over_and_lessons_reach_the_lead():
    from app.agents.principal_architect import TechnicalSpecificationOutput

    spec = TechnicalSpecificationOutput.model_construct(
        product_scope="x", component_boundaries=["store module owns persistence"],
        domain_model=["Item {id, title}"], api_and_event_contracts=["addItem(title) -> Item"],
        data_flows=[], testing=["unit and end-to-end"],
    )
    text = build_milestone_planning_request(
        "plan", "goal", "/", specification=spec,
        carried_forward=["An empty note cannot be edited later (sprint 1 review, minor)"],
        lessons=["`node -e` was refused 5 times"],
    )["messages"][0]["content"]
    assert "addItem(title) -> Item" in text and "Item {id, title}" in text
    assert "Carried forward from earlier sprints" in text and "`carried_forward_decisions`" in text
    assert "`node -e` was refused 5 times" in text


# --- the workflow ---------------------------------------------------------------------------------------------------

def test_an_unready_plan_goes_back_to_the_lead_once_with_the_reasons(
    agents: ScriptedAgents, tmp_path: Any, enforced
) -> None:
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    unready = _plan(_order("backend", files=[]))
    ready = _plan(_order("backend", files=["acme-scheduling/backend.src"]), _order("testing", files=["acme-scheduling/test.src"]))
    agents.script("technical_lead", [responds_with(unready), responds_with(ready)])
    # The scripted builders write nothing, so each work order goes back to its builder once (LF.1299).
    agents.script("specialist_backend", [responds_with(_specialist()), responds_with(_specialist())])
    agents.script("specialist_testing", [responds_with(_specialist())] * 3)
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())])

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-work-orders")

    assert state["stage"] == "complete", state.get("error")
    second = agents.last_request_text("technical_lead")
    assert "YOUR PREVIOUS PLAN WAS NOT READY TO HAND OUT" in second
    assert "names no `files`" in second
    assert "No `testing` work order" in second
    # Asked in the lead's own conversation, which already holds the plan (plan PA.6).
    assert "The plan you just returned is above in this conversation" in second


def test_each_sprint_s_plan_gets_its_own_readiness_attempts(
    agents: ScriptedAgents, tmp_path: Any, enforced
) -> None:
    """Measured on one run: sprint 1 spent the three attempts, nothing reset the
    count, and sprint 2's first unready plan was dispatched without being sent
    back once."""
    from app.agents.scrum_master import SprintDefinition, SprintPlanOutput

    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(SprintPlanOutput(sprints=[
        SprintDefinition(goal="Sprint 1: booking", user_value="Patients can book"),
        SprintDefinition(goal="Sprint 2: reminders", user_value="Patients are reminded"),
    ]))])
    unready = _plan(_order("backend", files=[]))
    ready = _plan(_order("backend", files=["acme-scheduling/backend.src"]), _order("testing", files=["acme-scheduling/test.src"]))
    # Each visit with an unready plan is asked once more in its own conversation (plan PA.6): two calls a visit.
    agents.script("technical_lead", [responds_with(unready)] * 6 + [responds_with(unready), responds_with(ready)])
    agents.script("specialist_backend", [responds_with(_specialist())] * 6)
    agents.script("specialist_testing", [responds_with(_specialist())] * 8)
    agents.script("milestone_reviewer", [responds_with(_milestone_review())] * 3)
    agents.script("security_reviewer", [responds_with(_security_review())] * 3)

    start_workflow(_graph(), _document(), _repository(tmp_path), "run-work-orders-per-sprint")

    asked = [payload["messages"][-1]["content"] for payload in agents.requests["technical_lead"]]
    assert len(asked) == 8, len(asked)
    assert "YOUR PREVIOUS PLAN WAS NOT READY TO HAND OUT" not in asked[6]
    assert "YOUR PREVIOUS PLAN WAS NOT READY TO HAND OUT" in asked[7]


def test_when_the_attempts_run_out_the_best_one_is_dispatched(
    agents: ScriptedAgents, tmp_path: Any, enforced
) -> None:
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    # Each has one problem - no testing work order - and the first has the most
    # work orders, so it is the one the sprint gets.
    best = _plan(_order("backend", files=["acme-scheduling/a.src"]), _order("database", files=["acme-scheduling/b.src"]))
    thin = _plan(_order("backend", files=["acme-scheduling/a.src"]))
    # Each visit is asked once more in its own conversation (plan PA.6): two calls a visit.
    agents.script("technical_lead", [responds_with(best)] + [responds_with(thin)] * 5)
    agents.script("specialist_backend", [responds_with(_specialist())] * 3)
    agents.script("specialist_database", [responds_with(_specialist())] * 3)
    agents.script("specialist_testing", [responds_with(_specialist())] * 3)
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())])

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-best-attempt")

    assert len(agents.requests["technical_lead"]) == 6
    assert agents.requests["specialist_database"], "the best attempt's database work order was never dispatched"
    assert state["stage"] == "complete", state.get("error")


# --- what the harness puts right itself -----------------------------------------------------------------------------

@pytest.mark.parametrize(("given", "read"), [
    # One run's lead wrote each test case as {"given", "when", "then"}; the schema wanted strings, refused it, and
    # the next answer had no test cases.
    ({"test_cases": [{"given": "an item titled 'a'", "when": "it is renamed to 'b'", "then": "the list shows 'b'"}]},
     {"test_cases": ["Given an item titled 'a', when it is renamed to 'b', then the list shows 'b'"]}),
    ({"test_cases": [{"given": "g", "when": "w", "then": "t", "and": "nothing else changes"}],
      "files": [{"path": "src/items.py"}], "steps": [{"step": 1, "action": "write the handler"}]},
     {"test_cases": ["Given g, when w, then t; and nothing else changes"], "files": ["src/items.py"],
      "steps": ["step: 1; action: write the handler"]}),
    ({"test_cases": ["Given g, when w, then t"]}, {"test_cases": ["Given g, when w, then t"]}),
], ids=["given-when-then", "other-keys-and-a-single-key", "strings-untouched"])
def test_a_structured_item_is_read_as_a_line(given, read):
    task = SpecialistTask(specialist_role="backend", task_description="Add the edit path.", **given)

    assert {field: getattr(task, field) for field in read} == read


def test_a_pinned_project_directory_exists_before_anything_is_written(tmp_path):
    """Four to six calls a run were `ls` or a command in the pinned directory
    before any file had been written into it, each answered path_not_found."""
    from app.tools.repository import pin_the_directory_a_plan_names, pinned_project_directory

    pin_the_directory_a_plan_names(tmp_path, "Write shop-front/index.html and shop-front/app.js")

    assert pinned_project_directory(tmp_path) == "shop-front"
    assert (tmp_path / "shop-front").is_dir()
    assert list((tmp_path / "shop-front").iterdir()) == []


def _files_inside(root, *paths: str) -> list[str]:
    return list(with_paths_inside_the_project(_plan(_order("backend", files=list(paths))), root).delegated_tasks[0].files)


@pytest.mark.parametrize(("on_disk", "paths", "read"), [
    ([], ("src/app.js", "index.html", "/tests/unit/a.test.js"),
     ["app/src/app.js", "app/index.html", "app/tests/unit/a.test.js"]),
    ([], ("app/src/app.js", "docs/notes.md"), ["app/src/app.js", "docs/notes.md"]),
    (["tools"], ("tools/build.src",), ["tools/build.src"]),  # already at the top of the workspace
], ids=["gains-the-directory", "already-inside-or-docs", "top-of-the-workspace"])
def test_a_path_the_lead_names_is_read_inside_the_project(project, on_disk, paths, read):
    for name in on_disk:
        (project / name).mkdir()

    assert _files_inside(project, *paths) == read


@pytest.mark.parametrize(("on_disk", "read"), [
    (["shop-app", "shop_ap"], ["shop_ap/core.src"]),  # a near spelling on disk is left for the readiness check
    (["shop-app"], ["shop-app/core.src"]),  # a near spelling nothing has written is the project
], ids=["written-near-spelling", "unwritten-near-spelling"])
def test_a_near_spelling_of_the_project_is_the_project_only_if_nothing_wrote_it(tmp_path, on_disk, read):
    for name in on_disk:
        (tmp_path / name).mkdir()
    (tmp_path / ".project-directory").write_text("shop-app", encoding="utf-8")

    assert _files_inside(tmp_path, "shop_ap/core.src") == read


def test_without_a_project_directory_nothing_changes(tmp_path):
    plan = _plan(_order("backend", files=["src/app.js"]))

    assert with_paths_inside_the_project(plan, tmp_path) is plan


@pytest.mark.parametrize(("orders", "cases"), [
    # One run's lead answered `test_cases: []` for all seven work orders three times running, the third with
    # concrete acceptance criteria on every one.
    ([_order("ui_ux", test_cases=[], acceptance_criteria=["The form has a title field.", " "])],
     [["The form has a title field."]]),
    ([_order("backend")], [["Given x, when do_backend, then y"]]),  # cases the lead wrote are kept
    ([_order("testing", test_cases=[], acceptance_criteria=["suite passes"]),
      _order("documentation", test_cases=[], acceptance_criteria=["README explains setup"])], [[], []]),
], ids=["takes-its-criteria", "keeps-the-lead-s", "testing-and-documentation-left"])
def test_a_code_work_order_without_cases_takes_its_criteria(orders, cases):
    plan = with_test_cases_from_its_criteria(_plan(*orders))

    assert [list(task.test_cases) for task in plan.delegated_tasks] == cases


GOOD = _plan(_order("backend"), _order("ui_ux"), _order("testing"))
THIN = _plan(_order("ui_ux"))


@pytest.mark.parametrize(("current", "earlier", "kept_orders", "kept_problems"), [
    # One run's second attempt was six work orders with three small problems; the third, after a reasoning spiral,
    # was two - and the third was dispatched.
    ((THIN, ["a"]), (GOOD.model_dump_json(), ["b"]), 3, ["b"]),
    ((THIN, ["a"]), (GOOD.model_dump_json(), ["b", "c", "d", "e"]), 1, ["a"]),
    # Measured: four work orders with two problems lost to an earlier single work order with one, and the sprint
    # built one.
    ((_plan(_order("database"), _order("backend"), _order("testing"), _order("testing")), ["a", "b"]),
     (_plan(_order("backend")).model_dump_json(), ["no testing"]), 4, ["a", "b"]),
    ((_plan(), []), (_plan(_order("backend")).model_dump_json(), ["a", "b", "c"]), 1, ["a", "b", "c"]),
    ((THIN, ["a"]), ("", []), 1, ["a"]),
    ((THIN, ["a"]), ("{not json", ["b"]), 1, ["a"]),
], ids=["fewer-problems-per-order", "more-orders-not-at-any-cost", "fuller-plan-one-problem-more",
        "no-work-orders-never-wins", "nothing-earlier", "nothing-readable"])
def test_the_best_attempt_is_the_one_kept(current, earlier, kept_orders, kept_problems):
    kept, problems = _the_better_plan(current, earlier)

    assert (len(kept.delegated_tasks), problems) == (kept_orders, kept_problems)


class TestAVerificationThatBorrowsAFile:
    """One run's backend work order said "Verify with: node --test
    simple-to-do-list-app/tests/tasks.test.js"; the testing work order owned
    that file, and the backend specialist tried to write it seven times."""

    def _noted(self, *tasks):
        return with_borrowed_files_noted(_plan(*tasks)).delegated_tasks

    def test_the_owner_is_named_and_writing_it_is_ruled_out(self):
        backend, testing = self._noted(
            _order("backend", files=["app/tasks.js"], verification=["node --test app/tests/tasks.test.js"]),
            _order("testing", title="Unit tests", files=["app/tests/tasks.test.js"], verification=["node --test"]),
        )

        assert "`app/tests/tasks.test.js` is written by work order 2 (testing: Unit tests)" in backend.task_description
        assert "Do not write it yourself" in backend.task_description
        assert "written by" not in testing.task_description

    def test_a_path_relative_to_the_project_is_recognised(self):
        backend, _ = self._noted(
            _order("backend", files=["app/tasks.js"], verification=["node --test ./tests/tasks.test.js"]),
            _order("testing", files=["app/tests/tasks.test.js"]),
        )

        assert "app/tests/tasks.test.js" in backend.task_description

    def test_its_own_files_and_plain_commands_add_nothing(self):
        plan = _plan(
            _order("backend", files=["app/tasks.js"], verification=["node --check app/tasks.js", "npm test"]),
            _order("testing", files=["app/tests/tasks.test.js"]),
        )

        assert with_borrowed_files_noted(plan) is plan


class TestEveryFileTheSprintNamesHasAnOwner:
    """One run's sprint scope named index.html, style.css, app.js, ui.js and
    model.js; the plan covered only the state and storage modules, and the gap
    was found by the milestone review after the sprint had been built."""

    SCOPE = "Build the app.\nCreate index.html, style.css, app.js and state.js.\nAdd state.test.js."
    STATE = _plan(_order("backend", files=["app/state.js"]), _order("testing", files=["app/state.test.js"]))

    def test_a_named_file_no_work_order_lists_is_a_problem(self, enforced, project):
        problems = readiness_problems(self.STATE, project, sprint_scope=self.SCOPE)

        found = [p for p in problems if "no work order lists" in p]
        assert found and "index.html" in found[0] and "style.css" in found[0] and "app.js" in found[0]
        assert "state.js" not in found[0].split("lists")[0].replace("state.test.js", "")

    def test_a_file_that_already_exists_needs_no_work_order(self, enforced, project):
        for name in ("index.html", "style.css", "app.js"):
            (project / "app" / name).write_text("x", encoding="utf-8")

        problems = readiness_problems(self.STATE, project, sprint_scope=self.SCOPE)

        assert not any("no work order lists" in p for p in problems)

    def test_a_method_the_scope_mentions_is_not_a_file(self, enforced, project):
        """One run's plan covered every file and was handed back twice, then
        dispatched as not ready, for not listing `store.read` and `store.write`."""
        scope = (
            "- task-store.mjs: createTask(), parseTask(), serializeTask(), store.read(), store.write()\n"
            "- Unit tests for createTask(), store.read/write()\n"
            "- store.read returns an empty array on missing data."
        )
        plan = _plan(_order("backend", files=["app/task-store.mjs"]), _order("testing", files=["app/task-store.test.mjs"]))

        assert not any("no work order lists" in p for p in readiness_problems(plan, project, sprint_scope=scope))

    def test_an_extension_the_project_uses_is_still_a_file(self, enforced, project):
        """Not a fixed list of languages: what the work orders already write counts."""
        problems = readiness_problems(
            _plan(_order("backend", files=["app/main.zig"]), _order("testing", files=["app/main_test.zig"])),
            project, sprint_scope="Create main.zig and parser.zig.",
        )

        found = [p for p in problems if "no work order lists" in p]
        assert found and "parser.zig" in found[0] and "main.zig" not in found[0].replace("parser.zig", "")
