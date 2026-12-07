"""A UI stack must name the browser runner, because saying so in the prompt was not enough.

Measured on one run: for a brief asking for a "Simple web-based interface with HTML/CSS/JavaScript" the stack came
back "Testing framework: node --test", arguing the page was "adequately verified by testing its core logic and manual
browser verification" - though the prompt says in capitals to name both runners and that there is no display. Its
specialists declared `@playwright/test` anyway, so the stack document contradicted the product: a blocking finding
(`_a_test_runner_the_stack_did_not_choose`) on a run otherwise clean, which fires against every well-behaved UI run.
"""

from __future__ import annotations

import pytest

from app.agents.stack_selector import the_browser_runner_this_stack_forgot


class Stack:
    def __init__(self, **fields: str) -> None:
        self.language = fields.get("language", "JavaScript")
        self.framework = fields.get("framework", "")
        self.frontend_framework = fields.get("frontend_framework", "")
        self.database = fields.get("database", "")
        self.testing_framework = fields.get("testing_framework", "")


class TestABrowserProductGetsTheRunner:
    def test_the_measured_stack_is_corrected(self) -> None:
        corrected = the_browser_runner_this_stack_forgot(
            Stack(
                framework="None (vanilla HTML/CSS/JS)",
                database="localStorage (browser-native)",
                testing_framework="node --test",
            )
        )

        assert corrected == "node --test for the logic, Playwright for the page"

    @pytest.mark.parametrize(
        "fields",
        (
            {"framework": "Express", "frontend_framework": "React", "testing_framework": "jest"},
            {"framework": "None (vanilla HTML/CSS/JS)", "testing_framework": "node --test"},
            {"framework": "FastAPI", "frontend_framework": "Vue", "testing_framework": "pytest"},
            {"framework": "Django", "frontend_framework": "Svelte", "testing_framework": "pytest"},
        ),
    )
    def test_any_stack_with_a_browser_in_it_is_corrected(self, fields: dict) -> None:
        corrected = the_browser_runner_this_stack_forgot(Stack(**fields))

        assert corrected is not None
        assert "Playwright" in corrected
        assert corrected.startswith(fields["testing_framework"]), (
            "the runner the stack chose must survive; the browser one is added "
            "beside it, not instead of it"
        )


class TestItLeavesEverythingElseAlone:
    @pytest.mark.parametrize(
        "declared",
        (
            "node --test for the logic, Playwright for the page",
            "vitest + Cypress",
            "jest and puppeteer",
            "pytest with Selenium",
        ),
    )
    def test_a_stack_already_naming_a_browser_runner_is_untouched(
        self, declared: str
    ) -> None:
        stack = Stack(framework="None (vanilla HTML/CSS/JS)", testing_framework=declared)

        assert the_browser_runner_this_stack_forgot(stack) is None

    @pytest.mark.parametrize(
        "fields",
        (
            {"language": "Python", "framework": "Click", "database": "SQLite", "testing_framework": "pytest"},
            {"language": "Go", "framework": "Gin", "database": "PostgreSQL", "testing_framework": "go test"},
            {"language": "Rust", "framework": "Axum", "database": "Postgres", "testing_framework": "cargo test"},
        ),
    )
    def test_a_product_with_no_browser_is_untouched(self, fields: dict) -> None:
        """A CLI or a backend API has no page to drive."""
        assert the_browser_runner_this_stack_forgot(Stack(**fields)) is None

    def test_a_stack_that_named_no_runner_is_untouched(self) -> None:
        """Nothing to add beside; a stack with no runner is a different fault."""
        stack = Stack(framework="None (vanilla HTML/CSS/JS)", testing_framework="")

        assert the_browser_runner_this_stack_forgot(stack) is None

    def test_a_missing_stack_does_not_raise(self) -> None:
        assert the_browser_runner_this_stack_forgot(None) is None


def test_the_corrected_stack_satisfies_both_checks(tmp_path) -> None:
    """The point of the repair: a workspace that no check objects to.

    With the stack naming only the logic runner, a project that installs
    Playwright is reported; with the browser runner named, it is not, and the
    check that demands Playwright is satisfied too.
    """
    import json

    from app.analysis.integration_checks import (
        _a_test_runner_the_stack_did_not_choose,
        _missing_playwright_for_ui,
    )

    (tmp_path / "package.json").write_text(
        json.dumps({"devDependencies": {"@playwright/test": "^1.63.0"}}), encoding="utf-8"
    )
    (tmp_path / "index.html").write_text(
        '<html><body><script type="module" src="app.js"></script></body></html>',
        encoding="utf-8",
    )
    (tmp_path / "app.js").write_text("export const a = 1;\n", encoding="utf-8")
    (tmp_path / "e2e").mkdir()
    (tmp_path / "e2e" / "ui.spec.js").write_text("import { test } from '@playwright/test';\ntest('opens', async ({ page }) => { await page.goto('/'); });\n", encoding="utf-8")
    files = [tmp_path / "package.json", tmp_path / "index.html", tmp_path / "app.js",
             tmp_path / "e2e" / "ui.spec.js"]

    before = Stack(
        framework="None (vanilla HTML/CSS/JS)", testing_framework="node --test"
    )
    assert _a_test_runner_the_stack_did_not_choose(files, tmp_path, before), (
        "this is the finding a UI run shipped with"
    )

    after = Stack(
        framework="None (vanilla HTML/CSS/JS)",
        testing_framework=the_browser_runner_this_stack_forgot(before) or "",
    )
    assert _a_test_runner_the_stack_did_not_choose(files, tmp_path, after) == []
    assert _missing_playwright_for_ui(files, tmp_path, after) == []


def _the_stack_is_chosen(tmp_path, testing_framework: str):
    """The stack selector's node, its stage answering a vanilla page tested by `testing_framework` alone."""
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    from app.agents.stack_selector import StackSelectorOutput, TechnologyStack
    from workflow_nodes import run_node

    chosen = StackSelectorOutput(technology_stack=TechnologyStack(
        language="JavaScript", framework="None (vanilla HTML/CSS/JS)", frontend_framework="",
        database="localStorage (browser-native)", testing_framework=testing_framework, product_kind="web_app",
        additional_tools=[],
    ), rationale="A page this small is adequately verified by manual browser verification.")
    update = run_node("stack_selector", {
        "repository": SimpleNamespace(root_path=str(tmp_path)), "document": SimpleNamespace(text="A notes page."),
        "product_intake": {"product_name": "Notes"}, "tools_models": {},
    }, str(tmp_path), {
        "app.graph.workflow.create_stack_selector_agent": lambda **kwargs: MagicMock(),
        "app.graph.workflow._run_gated_agent": lambda state, config, *, output_key, **kwargs: {output_key: chosen},
        "app.graph.workflow._the_stack_pack_for": lambda state, update: {},
    })
    return update, (tmp_path / "docs" / "technology_stack.md").read_text(encoding="utf-8")


def test_the_node_repairs_the_field_and_the_rationale_before_rendering_the_document(tmp_path) -> None:
    """The document readers see is rendered from the selection, so the repair
    has to happen before `_record_document`, not after."""
    update, document = _the_stack_is_chosen(tmp_path, "node --test")

    corrected = "node --test for the logic, Playwright for the page"
    selection = update["stack_selection"]
    assert selection.technology_stack.testing_framework == corrected
    assert corrected in document
    assert f"as recorded by the workflow: {corrected}" in selection.rationale
    assert "manual" not in selection.rationale and "manual" not in document


# --- the prose is corrected with the field -----------------------------------

#: One run's rationale, as the stage wrote it. The workflow recorded
#: "node:test for the logic, Playwright for the page" eleven lines above it,
#: and the architecture review raised the two as a blocking contradiction three
#: reviews running - against a document the architect cannot edit.
RATIONALE = (
    "Framework: None — vanilla HTML5 + CSS3. The app is a single list view.\n"
    "\n"
    "Testing framework: node:test — Node.js's built-in test runner (available since v18) "
    "with zero installation cost. It tests pure logic functions headlessly without any "
    "browser. Playwright is not needed because this product has no separate frontend layer "
    "to automate — the entire app IS the frontend, and its DOM interactions are verified by "
    "opening the single HTML file in a browser. Adding Playwright would install a browser "
    "binary (~300MB+) and its dependencies for an app that fits in 500 lines.\n"
    "\n"
    "Additional tools: None."
)
CORRECTED = "node:test for the logic, Playwright for the page"


def test_the_rationale_says_what_was_recorded_and_why_and_keeps_the_rest() -> None:
    from app.agents.stack_selector import the_rationale_for_the_corrected_runner

    text = the_rationale_for_the_corrected_runner(RATIONALE, CORRECTED)

    assert "Playwright is not needed" not in text and "Adding Playwright would install" not in text
    assert f"as recorded by the workflow: {CORRECTED}" in text and "no display" in text
    for kept in ("Framework: None — vanilla HTML5 + CSS3. The app is a single list view.",
                 "Node.js's built-in test runner (available since v18)",
                 "It tests pure logic functions headlessly without any browser.", "Additional tools: None."):
        assert kept in text


def test_a_sentence_that_checks_the_product_by_hand_is_dropped() -> None:
    from app.agents.stack_selector import the_rationale_for_the_corrected_runner

    text = the_rationale_for_the_corrected_runner(
        "A page this small is adequately verified by testing its core logic and manual "
        "browser verification. The logic is plain functions.",
        CORRECTED,
    )

    assert "manual" not in text
    assert "The logic is plain functions." in text


def test_an_empty_rationale_still_says_what_was_recorded() -> None:
    from app.agents.stack_selector import the_rationale_for_the_corrected_runner

    assert the_rationale_for_the_corrected_runner("", CORRECTED).startswith(
        "Testing framework, as recorded by the workflow"
    )
