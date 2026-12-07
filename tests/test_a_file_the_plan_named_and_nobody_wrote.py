"""A file the plan named and nobody wrote is invisible to every other check.

Every cross-file check in `integration_checks` decides by comparing two files
that exist. A file that was planned and simply never written is referenced by
nothing, so there is no inconsistency on disk to find. The plan is the other
half of the comparison, and nothing was reading it.

Measured: one run's plan named `index.html` and the sprint finished with `app.js`,
`app.test.js`, `package.json`, `jest.config.cjs` and no HTML file. 34 tests passed,
0 failed, and the milestone reviewer raised it three times until the run hit the
revision limit. Another run's plan named `style.css` and nobody wrote it.

Language-agnostic by construction: it reads path-like tokens out of prose and
asks the filesystem. A finding is handed to the test round as already proven, so
a false one is a blocking defect that costs a remediation cycle. Measured false
findings, each now silent:

- a library written `Node.js`, `Vue.js`, `D3.js` (files are written `app.js`);
- a CSS selector such as `div.error` or `span.task-title` (only an allowlisted
  extension is a file);
- `app.test.js` planned and `app.test.mjs` built - reported eight times, and a
  fix stage then tried to rewrite the plan itself;
- a suffix pattern such as `.spec.ts`, which means "files ending in this".
"""

from __future__ import annotations

import pytest

from app.analysis.planned_files import files_the_plan_named_that_are_missing

#: One run's plan, verbatim from `sprint_1_summary.md`.
THE_PLAN_THAT_FAILED = [
    'Create simple-to-do-list/ project directory with package.json ("type": '
    '"module", jest test script, devDependencies for Jest + jsdom only)',
    "index.html with semantic HTML5 structure: <header>, form (#add-form) for task "
    "creation, unordered list container for tasks, embedded CSS within <style>",
    "app.js ES module exporting pure functions: loadTasks(), saveTasks(), addTask(), "
    "deleteTask()",
    "Jest test suite (app.test.js) with unit tests for addTask, deleteTask, "
    "loadTasks, saveTasks using mock storage adapters",
]


@pytest.fixture
def the_workspace_it_left(tmp_path):
    """Exactly what one run finished with: everything but the page."""
    project = tmp_path / "simple-to-do-list"
    project.mkdir()
    (project / "package.json").write_text('{"type": "module"}\n')
    (project / "app.js").write_text("export const addTask = () => {};\n")
    (project / "app.test.js").write_text("test('x', () => {});\n")
    (project / "jest.config.cjs").write_text("module.exports = {};\n")
    return tmp_path


def _missing(planned, root):
    (root / "placeholder.txt").write_text("x")
    return " ".join(files_the_plan_named_that_are_missing(planned, str(root)))


class TestTheRunThatFailed:
    def test_only_the_missing_page_is_reported_and_a_passing_suite_does_not_clear_it(self, the_workspace_it_left):
        problems = " ".join(files_the_plan_named_that_are_missing(THE_PLAN_THAT_FAILED, str(the_workspace_it_left)))

        assert "index.html" in problems
        for written in ("app.js", "app.test.js", "package.json"):
            assert written not in problems, written
        assert "passing suite says nothing about it" in problems
        assert "why the plan no longer needs it" in problems, "a plan may be revised, not silently not done"

    def test_the_page_appearing_settles_it(self, the_workspace_it_left):
        (the_workspace_it_left / "simple-to-do-list" / "index.html").write_text("<!doctype html><html></html>")

        assert files_the_plan_named_that_are_missing(THE_PLAN_THAT_FAILED, str(the_workspace_it_left)) == []


@pytest.mark.parametrize("planned", ["index.html", "todo-app/index.html"])
def test_a_bare_name_or_a_full_path_matches_a_file_inside_the_project(tmp_path, planned):
    (tmp_path / "todo-app").mkdir()
    (tmp_path / "todo-app" / "index.html").write_text("<html></html>")

    assert files_the_plan_named_that_are_missing([planned], str(tmp_path)) == []


@pytest.mark.parametrize(
    "planned,written,missing",
    [
        (["Add Cargo.toml and src/main.rs"], ["Cargo.toml"], "main.rs"),
        (["Create go.mod and main.go for the service"], ["go.mod"], "main.go"),
        (["pom.xml plus App.java under src"], ["pom.xml"], "App.java"),
        (["pyproject.toml and app/__init__.py"], ["pyproject.toml"], "__init__.py"),
        (["Gemfile and config.ru for rack"], ["Gemfile"], "config.ru"),
        (["index.html, styles.scss"], ["index.html"], "styles.scss"),
        (["composer.json and public/index.php"], ["composer.json"], "index.php"),
    ],
)
def test_every_language_names_the_missing_one_and_not_the_written_one(tmp_path, planned, written, missing):
    for name in written:
        (tmp_path / name).write_text("x")

    problems = _missing(planned, tmp_path)

    assert missing in problems, problems
    for name in written:
        assert f"`{name}`" not in problems


@pytest.mark.parametrize(
    "planned,expected",
    [
        ("index.html with semantic HTML5 structure and a form", "index.html"),
        ("Create style.css with basic responsive CSS rules", "style.css"),
        ("Create task-list.js for rendering", "task-list.js"),
        ("Write app.js exporting the pure functions", "app.js"),
        ("Vendor d3.js into the project", "d3.js"),
        ("Add App.java under src/main", "App.java"),
        ("Add Program.cs to the project", "Program.cs"),
        ("Add Cargo.toml and main.rs", "Cargo.toml"),
        ("Add README.md describing the setup", "README.md"),
        ("Create Widget.vue for the panel", "Widget.vue"),
        ("Write docker-compose.yml for the services", "docker-compose.yml"),
        ("Add .env.example listing the keys", ".env.example"),
        ("Write the .eslintrc.json config", ".eslintrc.json"),
        ("Add schema.prisma and the migrations", "schema.prisma"),
        ("Create logo.svg for the header", "logo.svg"),
        ("Add openapi.yaml describing the routes", "openapi.yaml"),
        ("Add a Makefile target in build.gradle", "build.gradle"),
        ("Write notes.md for the maintainer", "notes.md"),
    ],
)
def test_a_planned_file_with_a_real_extension_is_reported(tmp_path, planned, expected):
    assert expected in _missing([planned], tmp_path), planned


@pytest.mark.parametrize(
    "planned",
    [
        # Prose and abbreviations.
        "Use jsdom for the DOM, e.g. for the render test",
        "Follow ADR-05 and section 3.2 of the specification",
        "Version 1.0.0 of the package",
        "The localStorage key is 'todo-tasks'",
        "Semantic HTML5 structure with a header",
        "Persist after every mutation i.e. on add and delete",
        "Target 80% coverage",
        "Users can create and delete tasks",
        # A documented limit: a dotfile with no extension has nothing to anchor on but the word itself.
        "Add a .gitignore for node_modules",
        # A library, written with a capitalised stem and `.js`.
        "Use Node.js built-in test runner for unit tests",
        "Target Node.js 20 and the ES2022 standard",
        "Build the view layer with Vue.js",
        "Use React.js with no build step",
        "Use Next.js for routing",
        "Render the chart with D3.js",
        "Three.js for the scene graph",
        "Chart.js for the dashboard",
        "Backbone.js is explicitly ruled out",
        # A CSS selector.
        "Show a div.error banner when storage is unavailable",
        "Style span.task-title with a strikethrough when completed",
        "Add input.checkbox to each task item",
        "Toggle the li.completed class on the list item",
        "Give the form a button.primary submit control",
        "Target ul.task-list in the stylesheet",
        # A suffix pattern.
        "Add Playwright tests in .spec.ts files",
        "Name unit tests with the .test.mjs suffix",
        "Ship type declarations as .d.ts",
        "Serve the bundle as .min.js",
    ],
)
def test_text_that_names_no_file_reports_nothing(tmp_path, planned):
    assert _missing([planned], tmp_path) == "", planned


class TestNeverGettingInTheWay:
    def test_an_unreadable_workspace_reports_nothing(self, tmp_path):
        """A check that cannot see the files cannot say one is absent."""
        assert files_the_plan_named_that_are_missing(["index.html"], str(tmp_path / "gone")) == []

    def test_an_empty_workspace_reports_nothing(self, tmp_path):
        """Before any stage has written, every planned file is legitimately absent."""
        assert files_the_plan_named_that_are_missing(["index.html"], str(tmp_path)) == []

    def test_the_list_is_capped(self, tmp_path):
        (tmp_path / "placeholder.txt").write_text("x")
        planned = [f"Create file{index}.ts for the module" for index in range(12)]

        assert len(files_the_plan_named_that_are_missing(planned, str(tmp_path))) <= 4

    def test_none_of_it_raises_on_junk(self, tmp_path):
        assert "index.html" in _missing([None, "", 123, "index.html"], tmp_path)  # type: ignore[list-item]

    def test_a_node_modules_file_does_not_satisfy_a_plan(self, tmp_path):
        """A dependency's `index.html` is not the product's page."""
        vendored = tmp_path / "app" / "node_modules" / "thing"
        vendored.mkdir(parents=True)
        (vendored / "index.html").write_text("<html></html>")
        (tmp_path / "app" / "app.js").write_text("x")

        assert files_the_plan_named_that_are_missing(["index.html"], str(tmp_path)) != []

    def test_a_library_that_is_vendored_stays_silent(self, tmp_path):
        (tmp_path / "vendor").mkdir()
        (tmp_path / "vendor" / "Chart.js").write_text("x")

        assert files_the_plan_named_that_are_missing(["Bundle Chart.js into vendor/"], str(tmp_path)) == []

    def test_the_allowlist_covers_what_the_checks_collect(self):
        """A language the cross-file checks read must not be a language this drops."""
        from app.analysis.integration_checks import _COLLECTED_SUFFIXES
        from app.analysis.planned_files import _REALLY_AN_EXTENSION

        collected = {suffix.lstrip(".") for suffix in _COLLECTED_SUFFIXES}

        assert collected <= _REALLY_AN_EXTENSION, sorted(collected - _REALLY_AN_EXTENSION)


class TestAnExtensionThatMeansTheSameThing:
    @pytest.fixture
    def a_project(self, tmp_path):
        project = tmp_path / "task-manager"
        project.mkdir()
        (project / "app.test.mjs").write_text("x")
        (project / "index.html").write_text("x")
        (project / "config.yaml").write_text("x")
        (project / "main.js").write_text("x")
        return tmp_path

    @pytest.mark.parametrize(
        "planned",
        [
            "Build app.test.js with unit tests",
            "Build app.test.cjs with unit tests",
            "Create index.htm for the page",
            "Add config.yml for the settings",
            "Build app.test.mjs with unit tests",
        ],
    )
    def test_an_interchangeable_extension_counts_as_delivered(self, a_project, planned):
        assert files_the_plan_named_that_are_missing([planned], str(a_project)) == [], planned

    def test_a_different_language_is_not_the_same_file(self, a_project):
        """`main.js` exists; a plan asking for `main.py` is not answered by it."""
        problems = files_the_plan_named_that_are_missing(["Add main.py for the service"], str(a_project))

        assert any("main.py" in problem for problem in problems)


class TestItReachesTheTestRound:
    def test_the_brief_carries_the_missing_file(self, the_workspace_it_left):
        """The stage whose job is finding defects, inside the sprint."""
        from app.agents.specialists import build_test_run_request

        brief = build_test_run_request(
            "Users can create and delete tasks",
            ["app.js"],
            str(the_workspace_it_left),
            "javascript",
            planned=THE_PLAN_THAT_FAILED,
        )["messages"][0]["content"]

        assert "index.html" in brief
        assert "Already proven by reading the files" in brief

    def test_a_brief_without_a_plan_is_unchanged(self, the_workspace_it_left):
        """Every existing caller passes no plan and must get what it always got."""
        from app.agents.specialists import build_test_run_request

        brief = build_test_run_request(
            "Users can create and delete tasks",
            ["app.js"],
            str(the_workspace_it_left),
            "javascript",
        )["messages"][0]["content"]

        assert "index.html" not in brief
        assert "Run the unit, integration" in brief

    def test_the_workflow_passes_the_plan(self, the_workspace_it_left):
        """The test round's request names a file the sprint's scope and a work order planned and nobody wrote.

        Once checked on the source (the node is a closure over the compiled graph); now the node is run.
        """
        from types import SimpleNamespace
        from unittest.mock import patch

        from langgraph.checkpoint.memory import MemorySaver

        from app.agents.specialists import SpecialistOutput
        from app.graph.workflow import build_workflow_graph

        root = str(the_workspace_it_left)
        state = {
            "repository": SimpleNamespace(root_path=root),
            "milestone_plan": SimpleNamespace(
                selected_sprint_goal="Users can create and delete entries",
                milestone_scope=[THE_PLAN_THAT_FAILED[1]],
                delegated_tasks=[SimpleNamespace(task_description="Create style.css with basic responsive rules")],
            ),
            "test_round": 1,
            "specialist_outputs": {},
            "review_defects": [],
            "current_sprint_index": 0,
        }
        asked = []

        def gated(state, config, *, initial_request, **kwargs):
            asked.append(initial_request["messages"][0]["content"])
            return {"__test_result__": SpecialistOutput(changed_files=[], defects=[])}

        with patch("app.graph.acceptance_nodes.acceptance_for_round", return_value=("Failing", [])), \
             patch("app.graph.acceptance_nodes.reopen_the_suite_for", return_value=None), \
             patch("app.graph.acceptance_nodes.beyond_repair", return_value=[]), \
             patch("app.graph.acceptance_nodes._failing_due", return_value=(["criterion-1"], "npm test")), \
             patch("app.graph.workflow._run_unit_tests_procedurally", return_value=(False, "error")), \
             patch("app.graph.acceptance_nodes.interface_defects", return_value=[]), \
             patch("app.graph.acceptance_nodes.failing_due_defects", return_value=[]), \
             patch("app.graph.workflow._run_gated_agent", side_effect=gated):
            graph = build_workflow_graph(checkpointer=MemorySaver(), repo_root=root)
            graph.nodes["test_and_triage"].bound.invoke(state, {"configurable": {"thread_id": "t", "run_id": "r"}})

        assert asked, "the test round ran its stage"
        assert "index.html" in asked[0], "the sprint's scope is read"
        assert "style.css" in asked[0], "each work order's description is read"
