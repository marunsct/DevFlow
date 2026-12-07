"""Installing a package the brief rules out is refused at the moment it enters.

Every other check finds a forbidden dependency downstream (a milestone review, a sprint later). Eight of twenty-nine
recorded install commands added a named package (jsdom, jest, jest-environment-jsdom, text-encoding) to a project whose
brief said "No external dependencies beyond basic HTML/CSS/JS"; the other twenty-one were a bare `npm install`, which
adds nothing. A test-scoped install is let through: refused, one run installed `@playwright/test` without the flag,
leaving it out of `package.json`, and the milestone reviewer filed that as a blocking defect from the other direction.
"""

from __future__ import annotations

import pytest

from app.tools.sandbox import _refuse_an_install_the_brief_rules_out

NO_DEPENDENCIES = "- No external dependencies beyond basic HTML/CSS/JS\n"


def _docs(root, name="product_intake.md", text="# Product intake\n\n## Constraints\n\n" + NO_DEPENDENCIES):
    (root / "docs").mkdir()
    (root / "docs" / name).write_text(text)
    return str(root)


@pytest.fixture
def forbidding(tmp_path):
    return _docs(tmp_path)


@pytest.mark.parametrize("command", [
    ["npm", "install", "jsdom"],
    ["npm", "install", "jest"],
    ["yarn", "add", "jsdom"],
    ["pnpm", "add", "jsdom"],
])
def test_every_recorded_install_of_a_named_package_is_refused(forbidding, command):
    assert _refuse_an_install_the_brief_rules_out(command, forbidding)


@pytest.mark.parametrize("command", [
    ["npm", "install", "--save-dev", "jsdom"],
    ["npm", "install", "--save-dev", "jest-environment-jsdom"],
    ["npm", "install", "--save-dev", "text-encoding"],
    ["npm", "i", "-D", "@playwright/test"],
    ["npm", "install"],
    ["npm", "ci"],
    ["npm", "test"],
    ["npm", "run", "build"],
    ["node", "--test"],
    ["node", "--check", "app.js"],
])
def test_a_test_scoped_install_or_a_command_that_adds_nothing_is_left_alone(forbidding, command):
    assert _refuse_an_install_the_brief_rules_out(command, forbidding) == ""


@pytest.mark.parametrize("docs", [
    lambda root: _docs(root, text="# Product intake\n\nUse whatever libraries help.\n"),
    lambda root: str(root),
], ids=["a-brief-that-permits-dependencies", "no-intake-written-yet"])
def test_with_no_constraint_to_read_the_install_runs(tmp_path, docs):
    assert _refuse_an_install_the_brief_rules_out(["npm", "install", "jsdom"], docs(tmp_path)) == ""


def test_the_constraint_is_also_read_from_the_stack_document(tmp_path):
    root = _docs(tmp_path, "technology_stack.md", "# Stack\n\n" + NO_DEPENDENCIES)

    assert _refuse_an_install_the_brief_rules_out(["npm", "install", "jsdom"], root)


def test_the_refusal_quotes_the_brief_and_says_what_to_do_instead(forbidding):
    """A refusal with no way forward is how a stage burns its remaining calls."""
    refusal = _refuse_an_install_the_brief_rules_out(["npm", "install", "jsdom"], forbidding)

    assert "jsdom" in refusal and "No external dependencies beyond basic HTML/CSS/JS" in refusal
    assert "node:test" in refusal and "node:assert" in refusal and "without a DOM" in refusal
    assert "blocker in your report" in refusal
    # A test suite is not the product: without this the refusal and the testing rule contradict each other.
    assert "npm i -D" in refusal and "not shipped" in refusal
