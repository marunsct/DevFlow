"""A plan line that names user actions only to say they are not required states no requirement.

Measured on one run of a small library of four pure string functions, whose brief defers any interface, service
and persistence. The run finished `not_deliverable` with the locked acceptance suite and the unit tests green. Its
completion gap was this check's finding "This project's own documents require that a user can `create` ... and also
defer it", quoting its own milestone plan:

    - This revision's deliverable is the disposition of the three requested changes (user can `create`, `edit`,
      `rename`). All three are the same pattern-match false positive ...

The plan was answering the check: it had been sent back for those actions, and its revision said, in eight lines,
that they were a false positive and would not be built. Every one of those lines names the actions, so each
revision fed the check that sent it back - the loop `_DOCUMENTS_THAT_STATE_REQUIREMENTS` closes for reviews, here
through the plan.

Two shapes, both general: a line that disposes of the actions (a false positive, a descope, a requested change, a
disposition, beyond the brief, or the check's own words quoted back), and a list that is itself negated ("contains
no create/edit/rename criterion", "the absence of any create/edit/rename surface").
"""

from __future__ import annotations

import pytest

from app.analysis.integration_checks import (
    _a_required_action_nothing_implements,
    _actions_required_in,
    _actions_the_documents_require,
    _source_files,
)

#: The measured plan's lines that named the actions, verbatim, under the plan's own headings.
THE_MEASURED_PLAN = "\n".join([
    "# Milestone Plan - Replace the placeholder package with the four working functions",
    "",
    "## Milestone scope",
    "- This revision's deliverable is the disposition of the three requested changes (user can `create`, `edit`, "
    "`rename`). All three are the same pattern-match false positive against a pure four-function string library: "
    "the brief (docs/product_intake.md) defines exactly four pure helpers and explicitly defers any UI/CLI/service "
    "and any persistence; the locked acceptance suite has no create/edit/rename criterion; and a grep of the product "
    "code returns no create/edit/rename/delete/persist/cli/service surface. There is no object, no persistence and no "
    "user-facing surface, so those verbs describe operations on an object that does not exist.",
    "",
    "## Work orders",
    "",
    "### 1. Record the create/edit/rename descope decision request in the README - documentation",
    "",
    "**Task:**",
    "Append a short '## Open question: create / edit / rename' subsection to the existing "
    "text-toolkit-library/README.md, immediately after the current '## Scope' section. Do not rewrite or remove any "
    "existing content. The subsection records, in the product's own shipped documentation, the operator decision "
    "request that the descope of create/edit/rename-style operations requires, together with the evidence behind it. "
    "State plainly that textkit provides exactly four pure string functions (slugify, word_count, truncate, "
    "title_case) — the entire public surface declared by __all__ — and that the product brief defines no user "
    "interface, CLI, service, data model or persistence, so there is no persisted object and no user-facing surface "
    "for a create, edit or rename operation to act on; therefore any such operation would be a new requirement beyond "
    "the approved brief rather than a missing feature. List the evidence a future reader or operator can verify: the "
    "brief's Deferred scope excludes any UI/CLI/service and any persistence/storage; the locked acceptance suite "
    "(AC-1..AC-11) contains no create/edit/rename criterion; and the product code contains no "
    "create/edit/rename/delete/persist/cli/service surface. Record that this is an open question awaiting operator "
    "confirmation: if the operator confirms the descope, this subsection documents the decision; if the operator "
    "requires create/edit/rename operations, that is a new requirement beyond the approved brief and needs a new "
    "intake and sprint. This is the durable record the review asked to have made ('record why it was dropped' / "
    "'record their answer'); it documents existing behaviour and the pending decision and adds no product feature.",
    "",
    "**Steps:**",
    "5. List the verifiable evidence: (a) the brief's Deferred scope excludes 'Any user interface, CLI, or service' "
    "and 'Any persistence or storage'; (b) the locked acceptance suite (AC-1..AC-11) contains no create/edit/rename "
    "criterion; (c) the product code (textkit/__init__.py) contains no create/edit/rename/delete/persist/cli/service "
    "surface.",
    "",
    "**Test cases:**",
    "- Given the README; when a reader checks the evidence list; then it names the brief's Deferred scope, the locked "
    "acceptance suite's lack of a create/edit/rename criterion, and the absence of any create/edit/rename surface in "
    "the product code.",
    "",
    "## Integration notes",
    "- The single task appends an '## Open question: create / edit / rename' subsection to "
    "text-toolkit-library/README.md, recording the operator decision request and the evidence behind the descope. It "
    "touches no code, no test, and no harness file, so the passing acceptance suite (15 tests, AC-1..AC-11) and the "
    "unit suite are unaffected and remain green.",
    "- The three requested changes (create/edit/rename) are dispositioned as false positives, not built — see "
    "blockers and review_task_assignments for the evidence. No task builds them, because the brief does not ask for "
    "them and building them would invent product surface the intake explicitly defers and the locked acceptance "
    "suite does not test.",
    "",
    "## Review task assignments",
    "- Requested change 'user can `create`' -> task 1 (documentation): records the descope decision request and "
    "evidence in README.md '## Open question: create / edit / rename'. Dispositioned as a false positive — the quoted "
    "requirement text is a fragment of this workflow's own prior plan/review notes, not the operator's brief; "
    "docs/product_intake.md defines four pure helpers and defers any UI/CLI/service and persistence; the locked "
    "acceptance suite (AC-1..AC-11, all passing) has no create criterion; the product has no object model or "
    "persistence, so there is nothing to create. The durable record is written by task 1 and the operator "
    "confirmation is requested in blockers.",
    "",
    "## Blockers",
    "- OPERATOR CONFIRMATION REQUIRED (the reviewer's own offered alternative: 'put the descope to the operator and "
    "record their answer'). The three requested changes — user can `create`, `edit`, `rename` — cannot be built "
    "within the approved brief, and no planning stage has a mechanism to put the question to the operator, so it is "
    "recorded here for a human to answer. (3) The locked acceptance suite (the authority on done) has 15 tests over "
    "AC-1..AC-11, all currently passing, and none references create/edit/rename. If the operator genuinely requires "
    "create/edit/rename operations, that is a new requirement beyond the approved brief and needs a new intake and "
    "sprint, not this milestone.",
    "",
])

#: The product: four pure functions, none of them a user action.
THE_PRODUCT = (
    "__all__ = ['slugify', 'word_count', 'truncate', 'title_case']\n\n"
    "def slugify(text):\n    return text\n\n"
    "def word_count(text):\n    return len(text.split())\n\n"
    "def truncate(text, limit, suffix='...'):\n    return text\n\n"
    "def title_case(text):\n    return text\n"
)

#: The measured brief's own scope, in its words.
THE_BRIEF = (
    "## Scope\n"
    "- One small importable package (import textkit) providing four documented helpers.\n"
    "## Deferred scope\n"
    "- Any user interface, CLI, or service\n"
    "- Any persistence or storage\n"
)


@pytest.fixture
def a_project(tmp_path):
    def _build(plan: str):
        docs = tmp_path / "docs"
        docs.mkdir(exist_ok=True)
        (docs / "milestone_plan.md").write_text(plan)
        (docs / "product_intake.md").write_text(THE_BRIEF)
        package = tmp_path / "text-toolkit-library" / "textkit"
        package.mkdir(parents=True, exist_ok=True)
        (package / "__init__.py").write_text(THE_PRODUCT)
        return tmp_path

    return _build


class TestThePlanThatAnsweredTheCheck:
    def test_it_states_no_requirement(self, a_project):
        root = a_project(THE_MEASURED_PLAN)

        assert _actions_the_documents_require(root) == {}

    def test_no_finding_comes_from_it(self, a_project):
        root = a_project(THE_MEASURED_PLAN)

        assert _a_required_action_nothing_implements(_source_files(root), root, THE_BRIEF) == []

    @pytest.mark.parametrize(
        "line",
        [
            "- the locked acceptance suite contains no create/edit/rename criterion.",
            "- Acceptance: the code shows the absence of any add/edit/delete surface.",
            "- Acceptance criteria: the library has no search, sort or filter.",
            "- Acceptance criteria: it works without add/edit/delete.",
        ],
    )
    def test_a_negated_list_names_nothing_required(self, line):
        assert _actions_required_in(line + "\n", {}) == {}

    def test_the_check_s_own_words_quoted_back_are_not_a_requirement(self):
        line = (
            "- Acceptance: the finding \"This project's own documents require that a user can `edit`\" "
            "about add/edit/delete is answered in the README.\n"
        )

        assert _actions_required_in(line, {}) == {}


class TestARealRequirementStillBreaks:
    def test_a_plan_that_requires_actions_nothing_implements(self, a_project):
        root = a_project("## Acceptance criteria\n- Users can create, edit and rename notes.\n")

        problems = _a_required_action_nothing_implements(_source_files(root), root, "")

        assert any("`rename`" in problem for problem in problems), problems
        assert any("`create`" in problem for problem in problems), problems

    def test_a_requirement_beside_a_negated_list_survives(self):
        line = "- Acceptance: users can add, edit and delete notes; the suite has no sort/filter criterion.\n"

        found = _actions_required_in(line, {})

        assert {"add", "edit", "delete"} <= set(found)
        assert not {"sort", "filter"} & set(found)

    def test_the_measured_plan_does_not_hide_a_real_requirement_beside_it(self, a_project):
        root = a_project(THE_MEASURED_PLAN + "## Acceptance criteria\n- Users can create, edit and rename notes.\n")

        required = _actions_the_documents_require(root)

        assert {"create", "edit", "rename"} <= set(required)
        assert "Users can create" in required["rename"]
