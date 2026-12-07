"""An action the run's own documents enumerate and the product never builds.

Measured on two of three runs against one brief ("Users can add, edit, delete tasks"): the run's own intake had the
requirement right, and the product it built had no edit control, no edit handler and no test naming one; neither its
security review nor its milestone review raised it. The requirement is captured and then lost between the intake and
the code.
"""

from __future__ import annotations

import pytest

from app.analysis.integration_checks import (
    _a_required_action_no_test_covers,
    _a_required_action_nothing_implements,
    _severity_of,
    _source_files,
)

INTAKE = """# Product Intake

## Acceptance criteria
- Users can add, edit, delete tasks
- Tasks persist between page refreshes
"""


def _problems(root):
    return _a_required_action_nothing_implements(_source_files(root), root)


@pytest.fixture
def project(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "product_intake.md").write_text(INTAKE)
    (tmp_path / "index.html").write_text(
        '<!doctype html><html><body><script src="app.js"></script></body></html>'
    )
    return tmp_path


def test_the_action_that_went_missing_is_named(project):
    """One run's shape: add and delete built, edit dropped."""
    (project / "app.js").write_text(
        "function addTask(t) { return t; }\n"
        "function deleteTask(id) { return id; }\n"
    )

    problems = _problems(project)

    assert len(problems) == 1, problems
    assert "`edit`" in problems[0]
    assert "Users can add, edit, delete tasks" in problems[0], "it quotes the line it read the requirement from"
    assert "Either build it or record why it was dropped" in problems[0]


def test_a_product_that_implements_every_action_is_silent(project):
    (project / "app.js").write_text(
        "function addTask(t) { return t; }\n"
        "function editTask(id) { return id; }\n"
        "function deleteTask(id) { return id; }\n"
    )
    assert _problems(project) == []


def test_a_synonym_counts_as_the_action(project):
    """A product that calls editing `rename` has delivered `edit`."""
    (project / "app.js").write_text(
        "function addTask(t) { return t; }\n"
        "function renameTask(id) { return id; }\n"
        "function deleteTask(id) { return id; }\n"
    )
    assert _problems(project) == []


@pytest.mark.parametrize(
    "documents",
    [
        {"product_intake.md": "# Intake\n## Acceptance criteria\n- Users can delete tasks\n"},
        {
            "product_intake.md": "# Intake\n## Acceptance criteria\n- The app must be simple, fast and lightweight\n"
            "- Responsive design for mobile and desktop\n"
        },
        {"notes.md": "We considered whether to add, edit, delete in one screen.\n"},
        {},
    ],
    ids=["a-single-verb", "adjectives", "not-a-criterion", "no-documents"],
)
def test_documents_that_enumerate_no_actions_require_nothing(tmp_path, documents):
    """A single verb, adjectives ("simple, fast and lightweight"), prose outside a criterion and no documents at all
    are not a feature list."""
    (tmp_path / "docs").mkdir()
    for name, text in documents.items():
        (tmp_path / "docs" / name).write_text(text)
    (tmp_path / "app.js").write_text("const x = 1;\n")
    (tmp_path / "index.html").write_text("<html></html>")
    assert _problems(tmp_path) == []


class TestTheSynonymsAreEvidence:
    """Generic vocabulary must not be read as a delivered feature.

    The first version accepted `update`, `change`, `new`, `append` and `check`.
    One run, which has no way to edit a task, was reported clean because
    one comment in it reads "update closure so subsequent ops work".
    """

    @pytest.fixture
    def bare(self, project):
        (project / "app.js").write_text(
            "function addTask(t) { return t; }\n"
            "function deleteTask(id) { return id; }\n"
        )
        return project

    @pytest.mark.parametrize(
        "incidental",
        [
            "// update closure so subsequent ops work\n",
            "el.addEventListener('change', () => {});\n",
            "const d = new Date();\n",
            "parent.appendChild(node);\n",
            "const box = document.querySelector('input[type=checkbox]');\n",
        ],
    )
    def test_ordinary_code_is_not_evidence_of_editing(self, bare, incidental):
        bare_js = bare / "app.js"
        bare_js.write_text(bare_js.read_text() + incidental)

        problems = _problems(bare)

        assert len(problems) == 1, f"{incidental!r} was read as an edit feature"
        assert "`edit`" in problems[0]

    def test_a_css_class_is_not_a_filter_feature(self, tmp_path):
        """`active` and `completed` are in every to-do list, filtering or not."""
        (tmp_path / "docs").mkdir()
        (tmp_path / "docs" / "product_intake.md").write_text(
            "# Intake\n## Acceptance criteria\n- Users can filter, sort tasks\n"
        )
        (tmp_path / "index.html").write_text("<html></html>")
        (tmp_path / "style.css").write_text(".active { color: red }\n.completed {}\n")
        (tmp_path / "app.js").write_text("const x = 1;\n")

        problems = _problems(tmp_path)

        assert len(problems) == 2
        assert any("`filter`" in p for p in problems)
        assert any("`sort`" in p for p in problems)


class TestEvidenceIsBehaviourNotMarkup:
    """Three buttons that do nothing are the opposite of delivered.

    One run's milestone review found "Filter buttons (All/Active/Completed)
    are present in index.html with data-filter attributes and CSS styling, but
    no JavaScript handler exists for them". Markup and a stylesheet are not
    evidence that a user can do anything, and neither is a built-in method that
    happens to share the name.
    """

    @pytest.fixture
    def wants_filtering(self, tmp_path):
        (tmp_path / "docs").mkdir()
        (tmp_path / "docs" / "product_intake.md").write_text(
            "# Intake\n## Acceptance criteria\n- Users can add, filter, delete tasks\n"
        )
        (tmp_path / "task-utils.js").write_text(
            "export function addTask(t) { return t; }\n"
            # Array.prototype.filter, inside delete. Not a feature.
            "export function deleteTask(id, tasks) "
            "{ return tasks.filter(t => t.id !== id); }\n"
        )
        return tmp_path

    def test_buttons_and_stylesheet_alone_are_not_the_feature(self, wants_filtering):
        (wants_filtering / "index.html").write_text(
            "<!doctype html><html><body>\n"
            '<nav id="filter-buttons">\n'
            '<button data-filter="all" class="filter-btn">All</button>\n'
            "</nav>\n"
            '<script src="task-utils.js"></script></body></html>\n'
        )
        (wants_filtering / "style.css").write_text(".filter-btn { color: red }\n")

        problems = _problems(wants_filtering)

        assert any("`filter`" in p for p in problems), problems

    @pytest.mark.parametrize("files", [
        {"index.html": '<!doctype html><html><body><script src="ui.js"></script></body></html>',
         "ui.js": "function filterTasks(which) { return which; }\n"},
        {"index.html": '<!doctype html><html><body>\n<script type="module">\n'
                       "function filterTasks(which) { return which; }\n</script></body></html>\n"},
    ], ids=["in-a-script", "in-an-inline-module"])
    def test_a_handler_in_a_script_is_the_feature(self, wants_filtering, files):
        """One run kept its whole application inside the page."""
        for name, text in files.items():
            (wants_filtering / name).write_text(text)
        assert _problems(wants_filtering) == []


class TestADescopeTheRunAuthorisedItself:
    """Recorded is better than forgotten, and still not the run's call.

    One run's intake required editing and its specification then wrote "ADR-08 - Inline Editing: Deferred - not
    implemented in MVP"; its milestone reviewer cited the ADR to accept the milestone. The same workflow wrote the
    requirement and the deferral, so one cannot overrule the other.
    """

    @pytest.fixture
    def deferred(self, project):
        (project / "app.js").write_text(
            "function addTask(t) { return t; }\n"
            "function deleteTask(id) { return id; }\n"
        )
        return project

    def test_a_recorded_deferral_changes_the_finding(self, deferred):
        (deferred / "docs" / "technical_specification.md").write_text(
            "# Spec\n\n## Decisions (ADR)\n"
            "ADR-08 - Inline Editing: Deferred - not implemented in MVP\n"
        )

        problems = _problems(deferred)

        assert len(problems) == 1
        assert "also defer it" in problems[0]
        assert "ADR-08" in problems[0], "the finding must quote the line it found"
        assert "carries no authority" in problems[0]
        assert "put the descope to the operator" in problems[0]
        assert _severity_of(problems[0]) == "BREAKS", "a recorded deferral still blocks"

    def test_a_deferral_of_something_else_is_not_this_one(self, deferred):
        """`add` and `delete` are built; only a deferral of `edit` counts."""
        (deferred / "docs" / "technical_specification.md").write_text(
            "# Spec\n- Authentication is deferred to post-MVP.\n"
        )

        problems = _problems(deferred)

        assert "also defer it" not in problems[0]

    def test_a_built_feature_is_not_reported_however_it_is_described(self, project):
        """A deferral that was later reversed must not resurrect the finding."""
        (project / "app.js").write_text(
            "function addTask(t) { return t; }\n"
            "function editTask(id) { return id; }\n"
            "function deleteTask(id) { return id; }\n"
        )
        (project / "docs" / "technical_specification.md").write_text(
            "# Spec\nADR-08 - Inline Editing: Deferred - not implemented in MVP\n"
        )
        assert _problems(project) == []


class TestARequirementSectionIsEnoughOnItsOwn:
    """A heading says these lines are requirements; the wording need not.

    One run's intake stated, under "## Success measures", "All four CRUD operations (add, edit, delete, mark
    complete) work without errors": no actor, so the per-line reading matched nothing, and the run shipped with no
    way to edit unreported.
    """

    @pytest.fixture
    def under_a_heading(self, tmp_path):
        (tmp_path / "docs").mkdir()
        (tmp_path / "index.html").write_text(
            '<!doctype html><html><body><script src="app.js"></script></body></html>'
        )
        (tmp_path / "app.js").write_text(
            "function addTask(t) { return t; }\n"
            "function deleteTask(id) { return id; }\n"
        )
        return tmp_path

    @pytest.mark.parametrize(
        "heading",
        [
            "## Success measures",
            "## Acceptance criteria",
            "### Requirements",
            "## Definition of done",
            "## MVP candidates",
        ],
    )
    def test_a_bullet_under_a_requirement_heading_counts(
        self, under_a_heading, heading
    ):
        (under_a_heading / "docs" / "product_intake.md").write_text(
            f"# Intake\n\n{heading}\n"
            "- All four CRUD operations (add, edit, delete) work without errors\n"
        )

        problems = _problems(under_a_heading)

        assert len(problems) == 1 and "`edit`" in problems[0]
        assert "All four CRUD operations" in problems[0], "the finding quotes the line it read"

    def test_the_section_ends_at_the_next_heading(self, under_a_heading):
        """A later section must not inherit the previous one's authority."""
        (under_a_heading / "docs" / "product_intake.md").write_text(
            "# Intake\n\n## Success measures\n- Tasks persist across reloads\n\n"
            "## Deferred scope\n- We considered add, edit, delete in one screen\n"
        )
        assert _problems(under_a_heading) == []

    def test_an_ordinary_section_still_needs_the_wording(self, under_a_heading):
        (under_a_heading / "docs" / "product_intake.md").write_text(
            "# Intake\n\n## Notes\n- We discussed add, edit, delete at length\n"
        )
        assert _problems(under_a_heading) == []


def test_a_test_naming_the_action_is_not_the_product_doing_it(project):
    """One run was reported clean for `edit` because `app.test.mjs` named it while `app.js` had no edit anywhere.
    Whether the product does it and whether a test covers it are separate checks on separate files."""
    (project / "app.js").write_text("function addTask(t) { return t; }\nfunction deleteTask(id) { return id; }\n")
    (project / "app.test.mjs").write_text("import { test } from 'node:test';\ntest('edits a task title', () => {});\n")

    files = _source_files(project)
    built = _problems(project)
    tested = _a_required_action_no_test_covers(files, project)

    assert len(built) == 1 and "`edit`" in built[0], "the product does not do it"
    # `edit` is covered; `add` and `delete` are not named by this suite, so
    # the other check reports those instead - which is the point: the two
    # answer different questions about different files.
    assert not any("`edit`" in p for p in tested), "a test does name edit"


def test_an_action_built_in_a_server_language_is_built(tmp_path):
    """Measured on one gate run: search, priority and status filters lived in a Python router,
    the check read browser scripts alone, and a finished sprint was sent back as never having
    built `filter`."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "product_intake.md").write_text(
        "# Intake\n## Acceptance criteria\n- Users can add, delete and filter tasks\n")
    (tmp_path / "shop" / "routers").mkdir(parents=True)
    (tmp_path / "shop" / "routers" / "items.py").write_text(
        "def add_item(body): ...\ndef delete_item(item_id): ...\n"
        "def list_items(priority=None):\n    # Priority filter\n    return filter_by(priority)\n")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.ts").write_text("export const api = '/api';\n")

    assert _problems(tmp_path) == []


def test_a_component_s_markup_is_still_not_the_feature(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "product_intake.md").write_text(
        "# Intake\n## Acceptance criteria\n- Users can add, delete and filter tasks\n")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "List.vue").write_text(
        '<template><button class="filter-btn">Filter</button></template>\n'
        "<script>export function addItem() {}\nexport function deleteItem() {}</script>\n")

    assert any("`filter`" in problem for problem in _problems(tmp_path))
