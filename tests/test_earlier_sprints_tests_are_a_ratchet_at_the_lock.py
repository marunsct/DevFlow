"""The earlier sprints' tests are a ratchet, checked when a sprint's addition is locked (LF.2110).

Measured on a medium run: the runner took files in name order; sprint 3's file sorted before two of sprint 2's, spent a
sign-in limit first and passed, and sprint 2's files failed whole (0 of 19). Nothing checked the earlier tests when the
addition was locked: the fall was first seen in a fix round, and fixers were sent at a product that had not changed.
The guard for it (LF.1895) fired only at fix time, only for three or more 429s.

- a sprint's new test files are named to run after the earlier sprints';
- at the addition's lock, an earlier test that passed at the last acceptance and fails beside the addition - any status,
  any count - with the product unchanged since, sends the addition back to its writers.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from app import ci
from app.acceptance import by_sprint, suite
from tests.the_acceptance_review import a_service_suite, measured, reviewed

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
EARLIER = """import { test, expect } from '@playwright/test';
test('[AC-1] keeps a record', async ({ request }) => {
  expect((await request.post('/api/items', { data: { title: 'a' } })).status()).toBe(201);
});
"""
ADDED = """import { test, expect } from '@playwright/test';
test('[AC-2] shares a record', async ({ request }) => {
  expect((await request.post('/api/items/1/share', { data: { with: 'b' } })).status()).toBe(201);
});
"""
KEPT = "items.spec.js › [AC-1] keeps a record"
SHARES = "s02_more.spec.js › [AC-2] shares a record"
NOT_BUILT = "Error: expect(received).toBe(expected)\n\n    Expected: 201\n    Received: 404\n"
CONFLICT = "Error: expect(received).toBe(expected)\n\n    Expected: 201\n    Received: 409\n"


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), "-c", "user.email=h@e", "-c", "user.name=h", *args], check=True,
                   capture_output=True)


def _sprint_two_open(root: Path) -> Path:
    """Sprint 1's file locked and accepted passing, the product committed; sprint 2's addition written."""
    a_service_suite(root, EARLIER, name="items.spec.js", criteria=("AC-1", "AC-2"))
    (root / "notes" / "src").mkdir(parents=True, exist_ok=True)
    (root / "notes" / "src" / "app.ts").write_text("export const createApp = () => null;\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "sprint 1 accepted")
    suite.lock(root)
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    ci.save(root, ci.Snapshot(label="accepted", commit=head, acceptance={KEPT: "passed"}, acceptance_ran=True),
            accepted=True)
    by_sprint.open_for(root, ["AC-2"], sprint=2, of=2)
    (root / "notes" / "acceptance" / "more.spec.js").write_text(ADDED, encoding="utf-8")
    return root


def _review(root: Path, *tests):
    return reviewed(root, measured(*tests), saved={by_sprint.BY_SPRINT: True})


def test_an_earlier_test_that_falls_beside_the_addition_sends_it_back_to_its_writers(tmp_path):
    root = _sprint_two_open(tmp_path)

    update, _ = _review(root, (KEPT, "failed", CONFLICT), (SHARES, "failed", NOT_BUILT))

    assert update["stage"] == "acceptance_author"
    [said] = [item for item in update["acceptance_feedback"] if "passed when the last sprint was accepted" in item]
    assert f"`{KEPT}`" in said and "409" in said and "`notes/acceptance/s02_more.spec.js`" in said
    assert not BANNED.search(said)


def test_a_sprint_s_new_file_is_named_to_run_after_the_earlier_sprints(tmp_path):
    root = _sprint_two_open(tmp_path)

    _review(root, (KEPT, "passed"), (SHARES, "failed", NOT_BUILT))

    names = sorted(path.name for path in suite.suite_files(root))
    assert names == ["items.spec.js", "s02_more.spec.js"]


def test_the_earlier_tests_all_passing_beside_the_addition_raise_nothing(tmp_path):
    root = _sprint_two_open(tmp_path)

    update, _ = _review(root, (KEPT, "passed"), (SHARES, "failed", NOT_BUILT))

    assert not any("passed when the last sprint was accepted" in item for item in update.get("acceptance_feedback") or [])


def test_an_earlier_test_that_falls_after_the_product_changed_is_not_the_addition_s(tmp_path):
    root = _sprint_two_open(tmp_path)
    (root / "notes" / "src" / "app.ts").write_text("export const createApp = () => 1;\n", encoding="utf-8")

    update, _ = _review(root, (KEPT, "failed", CONFLICT), (SHARES, "failed", NOT_BUILT))

    assert not any("passed when the last sprint was accepted" in item for item in update.get("acceptance_feedback") or [])


def test_a_sprint_s_writers_are_told_the_start_of_their_files_names():
    from types import SimpleNamespace

    told = by_sprint.note(2, 3, [SimpleNamespace(id="AC-3")], ["items/acceptance/s01_items.spec.js"])

    assert "`s02_`" in told and "earlier sprints' files" in told
    assert not BANNED.search(told)
