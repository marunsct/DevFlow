"""A repair of a locked test may correct a check, not take one out the harness never showed cannot hold (LF.2010).

Measured on one full-stack run: a dispute ruled two locked page tests wrong because the brief did not say the status
shown changes at once - the QA lead's judgement alone - and their repair deleted the check that the status shown on
the page changed. Each kept three of its four checks, over the half the re-lock asked for, so the suite was locked
again unread; the product then failed the hidden tests of that very behaviour.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app.acceptance import junit, suite, suite_repair
from app.graph import acceptance_nodes
from app.stacks import contract, pack_named

TITLE = "[AC-1] Changing the status of an entry via the page"
HEAD = "import { test, expect } from '@playwright/test';\n\n"
LOCKED = f"""test('{TITLE}', async ({{ page }}) => {{
  const name = `Status Change ${{Date.now()}}`;
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('data-ready', 'true');
  await page.getByLabel('Name', {{ exact: true }}).fill(name);
  await page.getByRole('button', {{ name: 'Add', exact: true }}).click();
  const entry = page.getByRole('listitem').filter({{ hasText: name }});
  await entry.locator('button', {{ hasText: 'Started' }}).click();
  const entries = await page.evaluate(async () => (await fetch('/api/entries')).json());
  expect(entries.find((e) => e.name === name).status).toBe('started');

  // The badge shows the new status: a product could update the API but leave the page stale.
  const statusBadge = entry.getByText('Started', {{ exact: true }});
  await expect(statusBadge).toBeVisible();
}});

"""
#: The repair the run locked: the badge's check deleted, everything else kept.
DROPPED = LOCKED.split("\n  // The badge")[0] + "\n});\n\n"
#: A repair that corrects the badge's check instead.
CORRECTED = LOCKED.replace("await expect(statusBadge).toBeVisible();", "await expect(entry).toContainText(/started/i);")
#: Commented out, a check makes none.
COMMENTED = LOCKED.replace("  await expect(statusBadge).toBeVisible();", "  // await expect(statusBadge).toBeVisible();")
OTHER = """test('[AC-1] Removing an entry via the page', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Entries' })).toBeVisible();
});
"""
BRIEF = "# Brief\n## Features\n- Keep a list of entries and move each between statuses\n"


def _under_repair(tmp_path, *, on=suite_repair.ON_A_JUDGEMENT):
    contract.write(tmp_path, pack_named("fullstack-node"), "entries", "Entries")
    folder = tmp_path / "entries" / "acceptance"
    folder.mkdir(parents=True, exist_ok=True)
    spec = folder / "entries.spec.js"
    spec.write_text(HEAD + LOCKED + OTHER)
    suite.save_criteria(tmp_path, [SimpleNamespace(id="AC-1", text="Change an entry's status", source="brief")])
    suite.lock(tmp_path)
    suite.unlock(tmp_path)
    suite.repairing(tmp_path, [TITLE], on=on)
    return spec


def test_a_repair_sent_on_a_ruling_that_drops_a_check_is_named_with_the_check(tmp_path):
    spec = _under_repair(tmp_path)
    spec.write_text(HEAD + DROPPED + OTHER)

    [finding] = suite.repairs_that_dropped_checks(tmp_path)

    assert "entries/acceptance/entries.spec.js" in finding and TITLE in finding
    assert "await expect(statusBadge).toBeVisible();" in finding
    assert "2 check(s)" in finding and "with 3" in finding


@pytest.mark.parametrize("repaired", [CORRECTED, LOCKED.replace("'Started', { exact: true }", "/started/i")],
                         ids=["check-rewritten", "locator-loosened"])
def test_a_repair_that_corrects_a_check_is_not_named(tmp_path, repaired):
    spec = _under_repair(tmp_path)
    spec.write_text(HEAD + repaired + OTHER)
    assert suite.repairs_that_dropped_checks(tmp_path) == []


def test_a_check_commented_out_is_one_taken_out(tmp_path):
    spec = _under_repair(tmp_path)
    spec.write_text(HEAD + COMMENTED + OTHER)
    assert len(suite.repairs_that_dropped_checks(tmp_path)) == 1


def test_a_test_whose_fault_the_harness_showed_may_lose_a_check(tmp_path):
    spec = _under_repair(tmp_path, on=suite_repair.ON_THE_CHECKS)
    spec.write_text(HEAD + DROPPED + OTHER)
    assert suite.repairs_that_dropped_checks(tmp_path) == []


def test_a_test_a_dispute_sent_and_the_harness_proved_may_lose_a_check(tmp_path):
    spec = _under_repair(tmp_path)
    suite_repair.shown(tmp_path, [f"entries.spec.js › {TITLE}"])
    spec.write_text(HEAD + DROPPED + OTHER)
    assert suite.repairs_that_dropped_checks(tmp_path) == []


def test_nothing_is_named_outside_a_repair(tmp_path):
    spec = _under_repair(tmp_path)
    suite.lock(tmp_path)
    spec.write_text(HEAD + DROPPED + OTHER)
    assert suite.repairs_that_dropped_checks(tmp_path) == []


@pytest.mark.parametrize("path, locked, repaired", [
    ("t/test_api.py", "def test_x(c):\n    r = c.get('/')\n    assert r.status_code == 200\n    assert r.json() == []\n",
     "def test_x(c):\n    r = c.get('/')\n    assert r.status_code == 200\n"),
    ("api_test.go", "func TestX(t *testing.T) {\n\tif a != 1 {\n\t\tt.Errorf(\"a\")\n\t}\n\tif b != 2 {\n\t\tt.Fatalf(\"b\")\n\t}\n}\n",
     "func TestX(t *testing.T) {\n\tif a != 1 {\n\t\tt.Errorf(\"a\")\n\t}\n}\n"),
    ("tests/api.rs", "#[test]\nfn x() {\n    assert_eq!(a, 1);\n    assert!(b);\n}\n", "#[test]\nfn x() {\n    assert_eq!(a, 1);\n}\n"),
    ("ApiTest.java", "@Test\nvoid x() {\n  assertEquals(1, a);\n  assertThat(b).isTrue();\n}\n",
     "@Test\nvoid x() {\n  assertEquals(1, a);\n}\n"),
    ("ApiTests.cs", "[Fact]\npublic void X() {\n  Assert.Equal(1, a);\n  b.Should().BeTrue();\n}\n",
     "[Fact]\npublic void X() {\n  Assert.Equal(1, a);\n}\n"),
    ("spec/api_spec.rb", "it 'x' do\n  expect(a).to eq(1)\n  assert_equal 2, b\nend\n", "it 'x' do\n  expect(a).to eq(1)\nend\n"),
    ("tests/ApiTest.php", "public function testX() {\n  $this->assertSame(1, $a);\n  $this->assertTrue($b);\n}\n",
     "public function testX() {\n  $this->assertSame(1, $a);\n}\n"),
], ids=["python", "go", "rust", "java", "csharp", "ruby", "php"])
def test_each_language_s_checks_are_read_in_its_own_spelling(path, locked, repaired):
    assert len(suite.checks_a_repair_dropped(path, locked, repaired)) == 1
    assert suite.checks_a_repair_dropped(path, locked, locked) == []


def _reviewed(monkeypatch, tmp_path, spec, *, rounds):
    measured: list[str] = []

    def the_suite_in_the_sandbox(root, **kwargs):
        measured.append(spec.read_text())
        return suite.AcceptanceResult(ran=True, exit_code=1, command="npx playwright test", report=junit.Report(
            found=True, tests=[junit.TestResult(name=TITLE, outcome="passed"),
                               junit.TestResult(name="[AC-1] Removing an entry via the page", outcome="passed")]))

    monkeypatch.setenv("TARGETED_SUITE_REPAIR", "on")
    monkeypatch.setattr(suite, "run", the_suite_in_the_sandbox)
    monkeypatch.setattr("app.acceptance.spec_dry_run.findings", lambda root: [])  # the dry run is a process
    monkeypatch.setattr("app.agents.acceptance_reviewer.create_acceptance_reviewer_agent", lambda *a, **k: object())
    monkeypatch.setattr("app.graph.workflow._run_gated_agent", lambda state, config, *, output_key, next_stage, **k: {
        output_key: SimpleNamespace(approved=True, findings=[]), "stage": next_stage})
    update = acceptance_nodes.acceptance_review(
        {"repository": SimpleNamespace(root_path=str(tmp_path)), "acceptance_round": rounds,
         "document": SimpleNamespace(text=BRIEF)},
        {"configurable": {"thread_id": "t"}},
        acceptance_nodes.Context(model=None, judgement_model=None, checkpointer=None, repo_root=None))
    return update, measured


def test_the_review_sends_the_repair_back_with_the_check_it_dropped_and_does_not_lock(monkeypatch, tmp_path):
    spec = _under_repair(tmp_path)
    spec.write_text(HEAD + DROPPED + OTHER)

    update, _ = _reviewed(monkeypatch, tmp_path, spec, rounds=1)

    assert not suite.is_locked(tmp_path)
    assert update.get("stage") == "acceptance_author"
    assert any("await expect(statusBadge).toBeVisible();" in str(item) for item in update.get("acceptance_feedback") or [])


def test_at_the_review_s_limit_the_test_goes_back_as_locked_rather_than_locked_weaker(monkeypatch, tmp_path):
    spec = _under_repair(tmp_path)
    spec.write_text(HEAD + DROPPED + OTHER)

    _, measured = _reviewed(monkeypatch, tmp_path, spec, rounds=acceptance_nodes.MAX_ACCEPTANCE_ROUNDS)

    assert measured and "await expect(statusBadge).toBeVisible();" in measured[0]
    assert "await expect(statusBadge).toBeVisible();" in spec.read_text()


def test_a_corrected_repair_is_still_locked_on_the_checks(monkeypatch, tmp_path):
    spec = _under_repair(tmp_path)
    spec.write_text(HEAD + CORRECTED + OTHER)

    _reviewed(monkeypatch, tmp_path, spec, rounds=1)

    assert suite.is_locked(tmp_path)


def test_a_dispute_s_proven_test_is_marked_so_its_repair_may_take_out_what_cannot_hold(monkeypatch, tmp_path):
    _under_repair(tmp_path)
    suite.lock(tmp_path)
    monkeypatch.setattr(acceptance_nodes, "_rewritten_in_one_call_each", lambda state, broken, model: False)
    proven = f"`entries.spec.js › {TITLE}` cannot pass for any product: the page lists records other tests made."
    judged = "`[AC-1] Removing an entry via the page` asserts what the standard never says."

    acceptance_nodes.reopen_the_suite_for(
        {"repository": SimpleNamespace(root_path=str(tmp_path)), "suite_repairs": 0},
        [proven, judged], reclassifying=True, proven=[proven])

    shown = suite_repair.shown_by_the_harness(tmp_path)
    assert any(TITLE in name for name in shown)
    assert not any("Removing an entry" in name for name in shown)


BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def test_the_finding_uses_none_of_the_banned_words(tmp_path):
    """Only the words the harness writes: the test's own title and code, quoted, are the suite's."""
    spec = _under_repair(tmp_path)
    spec.write_text(HEAD + DROPPED + OTHER)
    [finding] = suite.repairs_that_dropped_checks(tmp_path)
    assert not BANNED.search(re.sub(r"`[^`]*`", "", finding))
