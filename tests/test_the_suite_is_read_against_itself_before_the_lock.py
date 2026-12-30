"""The suite read against itself before it is locked (LF.2427-LF.2429).

Measured over a frozen week of small runs: two tests of a league service's file created a team under one name made
once for the file and both expected 201 while the suite's own refusal test said names are unique; a word-statistics
tool's check compared its own helper's answer with a literal; a page's test used a row's control right after asserting
the row hidden. Each locked with nothing named, and a product was bent to it or no product could pass it.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app.acceptance import suite
from app.acceptance import suite_against_itself as itself
from app.stacks import contract, pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _suite(tmp_path, pack: str, files: dict[str, str]):
    contract.write(tmp_path, pack_named(pack), "app", "App")
    folder = tmp_path / "app" / "acceptance"
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (folder / name).write_text(text)
    suite.save_criteria(tmp_path, [SimpleNamespace(id="AC-1", text="Register a team", source="brief")])
    return tmp_path


# --- (a) two tests create one unique value and both expect success ----------------------------------------------------

LEAGUE = """const { test, expect } = require('@playwright/test');

const SUFFIX = 'TM-' + Date.now() + '-' + Math.floor(Math.random() * 1000);

test('[AC-1] registers a team', async ({ request }) => {
  const res = await request.post('/teams', { data: { name: `Red Lions ${SUFFIX}` } });
  expect(res.status()).toBe(201);
});

test('[AC-2] refuses a name already taken whatever its case', async ({ request }) => {
  const first = await request.post('/teams', { data: { name: `Red Lions ${SUFFIX}` } });
  expect(first.status()).toBe(201);
  const again = await request.post('/teams', { data: { name: `red lions ${SUFFIX}` } });
  expect(again.status()).toBe(409);
});
"""
#: Each test makes its own name at run time.
OWN_NAMES = LEAGUE.replace(
    "  const res = await request.post('/teams', { data: { name: `Red Lions ${SUFFIX}` } });",
    "  const name = `Red Lions ${Date.now()}`;\n  const res = await request.post('/teams', { data: { name } });")
#: The suite never says a name is unique.
NO_REFUSAL = LEAGUE.replace("toBe(409)", "toBe(201)")


def test_two_tests_creating_one_name_made_once_for_the_file_are_named(tmp_path):
    root = _suite(tmp_path, "node-http-api", {"teams.spec.js": LEAGUE})

    [finding] = itself.tests_that_create_one_unique_value_twice(root)

    assert finding.startswith("`[AC-1] registers a team` and `[AC-2] refuses a name already taken whatever its case`")
    assert "'Red Lions ${SUFFIX}'" in finding and "`/teams`" in finding and "409" in finding
    assert not BANNED.search(finding)


@pytest.mark.parametrize("text", [OWN_NAMES, NO_REFUSAL], ids=["a-name-of-its-own", "nothing-says-unique"])
def test_a_value_of_its_own_or_no_unique_rule_is_not_named(tmp_path, text):
    root = _suite(tmp_path, "node-http-api", {"teams.spec.js": text})

    assert itself.tests_that_create_one_unique_value_twice(root) == []


#: The measured suite's shape: each test binds the name once, from the file's constant, and sends it by that name; the
#: refusal sends case variants from a list.
BOUND_ONCE = """import { test, expect } from '@playwright/test';

const SUFFIX = 'TM-' + Date.now() + '-' + Math.floor(Math.random() * 1000000000);

test('[AC-3] answers 201 with the name', async ({ request }) => {
  const name = `Red Lions ${SUFFIX}`;

  const created = await request.post('/teams', { data: { name } });
  expect(created.status()).toBe(201);
});

test('[AC-3] a name already taken in another case is refused with 409', async ({ request }) => {
  const name = `Blue Owls ${SUFFIX}`;
  const created = await request.post('/teams', { data: { name } });
  expect(created.status()).toBe(201);
  for (const variant of [`blue owls ${SUFFIX}`, `BLUE OWLS ${SUFFIX}`]) {
    const taken = await request.post('/teams', { data: { name: variant } });
    expect(taken.status()).toBe(409);
  }
});

test('[AC-3] a team is the same team in another case', async ({ request }) => {
  const submitted = `Red Lions ${SUFFIX}`;
  const created = await request.post('/teams', { data: { name: submitted } });
  expect(created.status()).toBe(201);
  const taken = await request.post('/teams', { data: { name: submitted.toUpperCase() } });
  expect(taken.status()).toBe(409);
});
"""


def test_a_name_bound_once_from_the_file_s_constant_is_the_same_value_in_each_test(tmp_path):
    root = _suite(tmp_path, "node-http-api", {"teams.spec.js": BOUND_ONCE})

    [finding] = itself.tests_that_create_one_unique_value_twice(root)

    assert finding.startswith("`[AC-3] answers 201 with the name` and `[AC-3] a team is the same team in another case`")
    assert "'Red Lions ${SUFFIX}'" in finding


@pytest.mark.parametrize("made, sent", [
    ("`Red Lions ${Date.now()}`", "submitted"), ("`Red Lions ${SUFFIX}-${Math.random()}`", "submitted"),
    ("`Red Lions ${suffix}`", "submitted"), ("`Red Lions ${SUFFIX}`", "submitted + ' II'"),
], ids=["the-clock-inside", "a-call-inside", "a-test-s-own", "worked-on"])
def test_a_name_made_anew_in_the_test_is_its_own(tmp_path, made, sent):
    text = BOUND_ONCE.replace("const submitted = `Red Lions ${SUFFIX}`;",
                              "const suffix = String(Date.now());\n  const submitted = " + made + ";").replace(
        "{ data: { name: submitted } }", "{ data: { name: " + sent + " } }")

    root = _suite(tmp_path, "node-http-api", {"teams.spec.js": text})

    assert itself.tests_that_create_one_unique_value_twice(root) == []


def test_a_command_s_suite_is_not_read_for_it(tmp_path):
    """A command's harness-kept setup runs each test in a directory of its own: nothing is shared."""
    root = _suite(tmp_path, "node-cli", {"teams.test.js": LEAGUE})

    assert itself.tests_that_create_one_unique_value_twice(root) == []


# --- (b) a check neither side of which comes from the product ---------------------------------------------------------

WORDSTATS = '''import re

WORD_RUN = re.compile(r"[^\\W_']+")


def expected_words(text):
    return WORD_RUN.findall(text.lower())


def test_ac7_an_apostrophe_stays_inside_a_word(run_cli, tmp_path):
    text = "It's well done"
    (tmp_path / "in.txt").write_text(text)
    finished = run_cli("words", "in.txt")
    assert finished.returncode == 0
    assert finished.stdout.split() == expected_words(text)
    assert expected_words(text) == ["it's", "well", "done"]
'''
#: Every check reads what the product printed.
READS_THE_PRODUCT = WORDSTATS.replace('    assert expected_words(text) == ["it\'s", "well", "done"]\n',
                                      '    assert finished.stdout.split() == ["it\'s", "well", "done"]\n')
LITERALS = '''def test_ac1_counts(run_cli):
    finished = run_cli("count", "a b")
    assert finished.stdout.strip() == "2"
    assert 1 + 1 == 2
'''


def test_a_check_of_the_test_s_own_helper_against_a_literal_is_named(tmp_path):
    root = _suite(tmp_path, "python-cli", {"test_words.py": WORDSTATS})

    [finding] = itself.checks_that_never_read_the_product(root)

    assert finding.startswith("`test_ac7_an_apostrophe_stays_inside_a_word`")
    assert 'expected_words(text) == ["it\'s", "well", "done"]' in finding and "`expected_words`" in finding
    assert not BANNED.search(finding)


def test_a_literal_compared_with_a_literal_is_named(tmp_path):
    root = _suite(tmp_path, "python-cli", {"test_count.py": LITERALS})

    [finding] = itself.checks_that_never_read_the_product(root)

    assert "`assert 1 + 1 == 2`" in finding


def test_checks_that_read_the_product_are_not_named(tmp_path):
    root = _suite(tmp_path, "python-cli", {"test_words.py": READS_THE_PRODUCT})

    assert itself.checks_that_never_read_the_product(root) == []


def test_a_helper_that_reaches_the_product_is_not_the_test_s_own(tmp_path):
    text = '''import subprocess


def words_of(text):
    return subprocess.run(["wordstats", text], capture_output=True, text=True).stdout.split()


def test_ac7_words(run_cli):
    assert words_of("It's well done") == ["it's", "well", "done"]
'''
    root = _suite(tmp_path, "python-cli", {"test_words.py": text})

    assert itself.checks_that_never_read_the_product(root) == []


PAGE = """const { test, expect } = require('@playwright/test');
const TITLE = 'Dune';

test('[AC-1] adds a book', async ({ page }) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/');
  await page.getByLabel('Title').fill(TITLE);
  const row = page.getByRole('listitem').filter({ hasText: TITLE });
  await expect(row).toHaveCount(1);
  expect(TITLE.length).toBeGreaterThan(5);
  expect(errors).toEqual([]);
});
"""


def _failed_at(name, where):
    return SimpleNamespace(ran=True, report=SimpleNamespace(found=True, tests=[
        SimpleNamespace(name=name, outcome="failed", message=f"Error: expect(received).toBeGreaterThan(expected)\n at {where}")]))


def test_a_check_of_a_test_s_own_value_is_named_only_where_it_failed(tmp_path):
    root = _suite(tmp_path, "node-http-api", {"books.spec.js": PAGE})

    assert itself.checks_that_never_read_the_product(root) == []
    [finding] = itself.checks_that_never_read_the_product(
        root, _failed_at("[AC-1] adds a book", "/w/app/acceptance/books.spec.js:11:3"))

    assert "TITLE.length" in finding and "failing at this very check" in finding
    assert itself.checks_that_never_read_the_product(
        root, _failed_at("[AC-1] adds a book", "/w/app/acceptance/books.spec.js:12:3")) == []


def test_a_list_a_page_s_handler_fills_comes_from_the_product(tmp_path):
    root = _suite(tmp_path, "node-http-api", {"books.spec.js": PAGE})

    found = itself.checks_that_never_read_the_product(
        root, _failed_at("[AC-1] adds a book", "/w/app/acceptance/books.spec.js:12:3"))

    assert found == []


def test_a_check_reached_only_on_what_the_product_gave_is_not_named(tmp_path):
    text = '''def test_ac2_lists(run_cli):
    finished = run_cli("list")
    if "Dune" not in finished.stdout:
        assert 1 == 2
'''
    root = _suite(tmp_path, "python-cli", {"test_list.py": text})

    assert itself.checks_that_never_read_the_product(root) == []


def test_a_test_followed_by_another_is_not_read_as_reaching_the_product_through_the_next_one_s_start(tmp_path):
    """The next test's opening line is not part of the one before: a test whose own lines read nothing of the product
    is a stand-in of its own (a sprint's placeholder), not a check that never reads the product."""
    text = "".join(f"def test_ac{n}_holds():\n    answer = {{'status': 404}}\n"
                   f"    assert answer['status'] == 200, 'the product answered 404'\n\n" for n in (1, 2))
    root = _suite(tmp_path, "python-cli", {"test_part.py": text})
    measured = SimpleNamespace(ran=True, report=SimpleNamespace(found=True, tests=[
        SimpleNamespace(name="test_ac1_holds", outcome="failed",
                        message="AssertionError: the product answered 404\nacceptance/test_part.py:3: AssertionError")]))

    assert itself.checks_that_never_read_the_product(root, measured) == []


# --- (c) a step on what the test has just shown is absent -------------------------------------------------------------

GONE_THEN_USED = """const { test, expect } = require('@playwright/test');

test('[AC-3] removes a team', async ({ request }) => {
  const made = await request.post('/teams', { data: { name: `Owls ${Date.now()}` } });
  const id = (await made.json()).id;
  const removed = await request.delete(`/teams/${id}`);
  expect(removed.status()).toBe(204);
  const read = await request.get(`/teams/${id}`);
  expect(read.status()).toBe(404);
  const renamed = await request.patch(`/teams/${id}`, { data: { name: 'Hawks' } });
  expect(renamed.status()).toBe(200);
});
"""
#: Made again before it is used.
MADE_AGAIN = GONE_THEN_USED.replace(
    "  const renamed",
    "  await request.put(`/teams/${id}`, { data: { name: 'Owls' } });\n  const renamed")
PAGE_HIDDEN_THEN_USED = """const { test, expect } = require('@playwright/test');

test('[AC-4] hides a book', async ({ page }) => {
  await page.goto('/');
  const row = page.getByRole('listitem').filter({ hasText: 'Dune' });
  await row.getByLabel('Hide').check();
  await expect(row).toBeHidden();
  await row.getByRole('combobox').selectOption('read');
});
"""


def test_a_route_used_again_after_the_test_showed_it_gone_is_named(tmp_path):
    root = _suite(tmp_path, "node-http-api", {"teams.spec.js": GONE_THEN_USED})

    [finding] = itself.steps_on_what_the_test_showed_absent(root)

    assert finding.startswith("`[AC-3] removes a team`") and "`/teams/${id}`" in finding
    assert "request.patch" in finding and not BANNED.search(finding)


def test_a_route_refused_to_one_caller_and_served_to_another_is_not_named(tmp_path):
    text = """const { test, expect } = require('@playwright/test');

test('[AC-5] a team is seen by its owner only', async ({ request }) => {
  const other = await request.get(`/teams/${ID}`, { headers: { authorization: STRANGER } });
  expect(other.status()).toBe(404);
  const mine = await request.get(`/teams/${ID}`, { headers: { authorization: OWNER } });
  expect(mine.status()).toBe(200);
});
"""
    root = _suite(tmp_path, "node-http-api", {"teams.spec.js": text})

    assert itself.steps_on_what_the_test_showed_absent(root) == []


def test_a_route_made_again_before_it_is_used_is_not_named(tmp_path):
    root = _suite(tmp_path, "node-http-api", {"teams.spec.js": MADE_AGAIN})

    assert itself.steps_on_what_the_test_showed_absent(root) == []


def test_a_page_step_on_a_row_just_asserted_hidden_is_named(tmp_path):
    root = _suite(tmp_path, "node-http-api", {"books.spec.js": PAGE_HIDDEN_THEN_USED})

    [finding] = itself.steps_on_what_the_test_showed_absent(root)

    assert finding.startswith("`[AC-4] hides a book`") and "`row`" in finding and not BANNED.search(finding)


def test_a_page_step_after_a_step_that_brings_it_back_is_not_named(tmp_path):
    text = PAGE_HIDDEN_THEN_USED.replace(
        "  await row.getByRole('combobox')", "  await page.getByLabel('Show hidden').check();\n  await row.getByRole('combobox')")
    root = _suite(tmp_path, "node-http-api", {"books.spec.js": text})

    assert itself.steps_on_what_the_test_showed_absent(root) == []


# --- each is one of the checks a lock and a test round read --------------------------------------------------------


_NOTHING_RAN = SimpleNamespace(ran=False, report=SimpleNamespace(found=False, tests=[]))


@pytest.mark.parametrize("pack,files,opening", [
    ("node-http-api", {"teams.spec.js": LEAGUE}, "`[AC-1] registers a team` and"),
    ("python-cli", {"test_words.py": WORDSTATS}, "`test_ac7_an_apostrophe_stays_inside_a_word`"),
    ("node-http-api", {"teams.spec.js": GONE_THEN_USED}, "`[AC-3] removes a team`"),
    ("node-http-api", {"books.spec.js": PAGE_HIDDEN_THEN_USED}, "`[AC-4] hides a book`"),
], ids=["one-value-twice", "never-reads-the-product", "a-route-used-after-removal", "a-row-used-after-hidden"])
def test_the_lock_s_checks_name_each_shape(tmp_path, pack, files, opening):
    root = _suite(tmp_path, pack, files)

    found = suite.tests_that_cannot_pass(root, _NOTHING_RAN)

    assert any(item.startswith(opening) for item in found), found
    assert all(item in found.read_from_text for item in found if item.startswith(opening))
