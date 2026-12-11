"""A browser test asserting a list of texts, in array form, on one element is the test's fault, never the product's.

The array form of `toContainText([...])`/`toHaveText([...])` on a locator compares one expected entry with each element
the locator matches, so on a locator that finds one element it never passes. Measured on one run: three locked tests
asserted `['Buy milk', 'Two litres']` on the one item found by its title; the item showed both, the failure printed an
expected array of two against a received array of one holding both texts, and fixers worked a right product for over
three hours before the sprint was planned again. Nothing named the tests.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.acceptance import array_on_one_element, junit, suite
from app.graph import first_failure
from app.stacks import contract, pack_named
from app.stacks.packs import _javascript as js

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
CORPUS = Path(__file__).parent / "fixtures" / "locked_suites"
TITLE = "[AC-3] an item shows its title and its note"

#: The failure as the run's defect carried it, verbatim.
MEASURED = ("Locator: getByRole('listitem').filter({ hasText: 'Buy milk' })  - Expected - 2 + Received + 1  "
            'Array [ - "Buy milk", - "Two litres", + "Buy milkTwo litresDoneEdit Delete" ]')

#: The same failure as the runner prints it, lines and all.
AS_PRINTED = """Error: expect(locator).toContainText(expected) failed

Locator: getByRole('listitem').filter({ hasText: 'Buy milk' })
Timeout: 5000ms
- Expected  - 2
+ Received  + 1

  Array [
-   "Buy milk",
-   "Two litres",
+   "Buy milkTwo litresDoneEdit Delete",
  ]

Call log:
  - Expect "toContainText" with timeout 5000ms
  - waiting for getByRole('listitem').filter({ hasText: 'Buy milk' })
"""

#: Captured from the runner on a locator that may find a list: the signature, but not proven.
ON_A_LIST = ("expect(locator).toContainText(expected) failed Locator: getByRole('listitem') Timeout: 1200ms - Expected "
             '- 2 + Received + 1 Array [ - "Buy milk", - "Two litres", + "Buy milkTwo litresDone", ] Call log: - Expect '
             '"toContainText" with timeout 1200ms')


# --- the signature, read from the failure -------------------------------------------------------------------------


@pytest.mark.parametrize("failure", [MEASURED, AS_PRINTED, f"\x1b[31m{AS_PRINTED}\x1b[39m"],
                         ids=["as-the-defect-carried-it", "as-printed", "coloured"])
def test_the_measured_failure_is_read_as_a_list_asserted_on_one_element(failure):
    found = array_on_one_element.read(failure)

    assert found is not None
    assert found.expected == ("Buy milk", "Two litres")
    assert found.received == ("Buy milkTwo litresDoneEdit Delete",)
    assert found.narrowed_to_one
    assert "array form on a single element; the one element's text contains every expected string" in found.evidence()


@pytest.mark.parametrize("locator", [
    "getByRole('listitem').first()", "getByRole('listitem').last()", "locator('li').nth(2)",
    "getByRole('listitem').filter({ hasText: /Two litres/ })",
])
def test_a_locator_that_says_it_finds_one_element_proves_it(locator):
    failure = AS_PRINTED.replace("getByRole('listitem').filter({ hasText: 'Buy milk' })", locator)

    assert array_on_one_element.read(failure).narrowed_to_one


def test_on_a_locator_that_may_find_a_list_it_is_read_but_not_proven():
    found = array_on_one_element.read(ON_A_LIST)

    assert found is not None and not found.narrowed_to_one


@pytest.mark.parametrize("failure", [
    # A list of two against a list of two: the page shows another item, the product's to answer.
    AS_PRINTED.replace("- Expected  - 2\n+ Received  + 1", "- Expected  - 1\n+ Received  + 1").replace(
        '-   "Buy milk",\n-   "Two litres",\n+   "Buy milkTwo litresDoneEdit Delete",',
        '    "Buy milk",\n-   "Two litres",\n+   "Oat milk",'),
    # The one element lacks one expected text.
    AS_PRINTED.replace("Buy milkTwo litresDoneEdit Delete", "Buy milkDoneEdit Delete"),
    # Nothing found at all.
    AS_PRINTED.replace('+   "Buy milkTwo litresDoneEdit Delete",\n', ""),
    # Another matcher.
    AS_PRINTED.replace("toContainText", "toHaveClass"),
    # A plain list comparison, with no locator: the product may have merged two records.
    'expect(received).toEqual(expected)\n\n- Expected  - 2\n+ Received  + 1\n\n  Array [\n-   "Buy milk",\n'
    '-   "Two litres",\n+   "Buy milkTwo litres",\n  ]',
    # A pattern among the expected entries: not read.
    AS_PRINTED.replace('-   "Two litres",', "-   /Two litres/,"),
], ids=["equal-lengths", "a-text-missing", "nothing-found", "another-matcher", "no-locator", "a-pattern"])
def test_any_other_failure_is_left_to_the_product(failure):
    assert array_on_one_element.read(failure) is None


def test_the_evidence_speaks_in_plain_words():
    evidence = array_on_one_element.read(AS_PRINTED.replace("Buy milk", "Alpha").replace("Two litres", "Beta")).evidence()

    assert not BANNED.search(evidence)


# --- routed to the QA lead, not to a fixer --------------------------------------------------------------------------


def test_before_a_fixer_is_sent_the_test_is_held_for_the_qa_lead_with_the_evidence(tmp_path):
    runs = [{"tests": [
        {"name": TITLE, "outcome": "failed", "message": AS_PRINTED},
        {"name": "[AC-3] an item is saved", "outcome": "failed",
         "message": "Error: expect(locator).toBeVisible() failed\n\nLocator: getByRole('listitem')\nExpected: visible"},
    ]}]

    held = first_failure.held_for_the_lead(tmp_path, runs)

    assert [name for name, _ in held] == [TITLE]
    assert "array form on a single element; the one element's text contains every expected string" in held[0][1]


def test_at_the_dispute_a_locator_of_one_element_is_proven_and_reopened_though_the_judge_keeps_it(tmp_path):
    from workflow_nodes import a_dispute

    _, asked = a_dispute(tmp_path, [(TITLE, "AC-3: an item shows its note", AS_PRINTED)], [], reopened={})

    assert len(asked["reopen"]) == 1
    sent = [item for item in asked["reopen"][0]["broken"] if item.startswith(f"`{TITLE}` cannot pass")]
    assert sent and "array form on a single element" in sent[0]
    assert asked["reopen"][0]["proven"]


def test_at_the_dispute_a_locator_that_may_find_a_list_is_put_to_the_judge(tmp_path):
    from workflow_nodes import a_dispute

    judged: list[str] = []

    def the_judge(state, config, *, initial_request, output_key, **kwargs):
        judged.append(" ".join(str(message["content"]) for message in initial_request["messages"]))
        return {output_key: object()}

    _, asked = a_dispute(tmp_path, [(TITLE, "AC-3: an item shows its note", ON_A_LIST)], [], reopened={},
                         patches={"app.graph.workflow._run_gated_agent": the_judge})

    assert judged and "array form on a single element" in judged[0]
    assert asked["reopen"] == []


# --- named when the suite is written ------------------------------------------------------------------------------


def _a_spec(listed: str = "item(page, 'Buy milk')", single: str = "item(page, 'Buy milk')",
            texts: str = "['Buy milk', 'Two litres']") -> str:
    return f"""import {{ test, expect }} from '@playwright/test';

const item = (page, title) => page.getByRole('listitem').filter({{ hasText: title }});

test('{TITLE}', async ({{ page }}) => {{
  await page.goto('/');
  await page.getByLabel('Title', {{ exact: true }}).fill('Buy milk');
  await page.getByLabel('Note', {{ exact: true }}).fill('Two litres');
  await page.getByRole('form').press('Enter');
  await expect({single}).toContainText('Buy milk');
  await expect({listed}).toContainText({texts});
}});
"""


@pytest.mark.parametrize("listed", ["item(page, 'Buy milk')", "page.getByRole('listitem').first()",
                                    "page.getByRole('listitem').nth(0)"])
def test_a_list_of_texts_on_a_locator_the_file_holds_to_one_element_is_found(listed):
    assert js.lists_of_texts_on_one_element(_a_spec(listed, single=listed)) == [(11, listed)]


@pytest.mark.parametrize("spec", [
    # No single text asserted on the same locator.
    _a_spec(single="page.getByRole('heading')"),
    # One string in the array: one element, one entry.
    _a_spec(texts="['Buy milk']"),
    # A locator that may find a list.
    _a_spec(listed="page.getByRole('listitem')", single="page.getByRole('listitem')"),
    # Not plain strings.
    _a_spec(texts="[title, /Two litres/]"),
    # Commented out.
    _a_spec().replace("  await expect(item(page, 'Buy milk')).toContainText([", "  // await expect(item(page, 'Buy milk')).toContainText(["),
], ids=["no-single-use", "one-string", "a-list-locator", "not-strings", "commented-out"])
def test_a_list_of_texts_that_may_hold_is_left_alone(spec):
    assert js.lists_of_texts_on_one_element(spec) == []


def test_the_stored_suites_that_passed_their_hidden_tests_give_no_finding():
    found = {str(path.relative_to(CORPUS)): hits
             for path in sorted(CORPUS.rglob("*.spec.*"))
             if (hits := js.lists_of_texts_on_one_element(path.read_text(encoding="utf-8", errors="replace")))}
    assert len(list(CORPUS.rglob("*.spec.*"))) >= 100
    assert found == {}


def _workspace(tmp_path: Path, spec: str) -> Path:
    contract.write(tmp_path, pack_named("fullstack-node"), "records", "Records")
    (tmp_path / "records" / "acceptance").mkdir(parents=True)
    (tmp_path / "records" / "acceptance" / "items.spec.js").write_text(spec, encoding="utf-8")
    return tmp_path


def test_the_suite_s_check_names_the_line_as_one_no_product_can_pass(tmp_path):
    root = _workspace(tmp_path, _a_spec())
    result = suite.AcceptanceResult(ran=True, report=junit.Report(found=True, tests=[
        junit.TestResult(name=TITLE, outcome="failed", message=AS_PRINTED)]))

    found = [item for item in suite.tests_that_cannot_pass(root, result) if "in array form" in item]

    assert len(found) == 1 and found[0].startswith("`records/acceptance/items.spec.js` line 11 ")
    assert not BANNED.search(found[0])


@pytest.mark.parametrize("name", ["fullstack-node", "browser-javascript", "browser-react"])
def test_every_pack_that_reads_locators_reads_this_too(name):
    assert pack_named(name).lists_on_one_element(_a_spec())


def test_what_the_check_names_settles_a_dispute(tmp_path):
    root = _workspace(tmp_path, _a_spec())

    shown = suite.what_the_code_shows_of(root, [TITLE, "[AC-1] an item is saved"])

    assert [name for name, _ in shown] == [TITLE]
