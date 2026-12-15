"""A quoted value handed to a helper of the suite's own that makes a new value from it on every call is no shared record.

Measured on one run: a locked suite named every person with `_unique_name("Ada")`, a helper returning
`f"{prefix}-{uuid4().hex[:8]}"`. The check that finds tests making what other tests make read "Ada" as one name six
tests shared, ruled two right tests unable to pass, the repair had nothing to change, and both criteria were deferred as
"may not be repaired again" - while the release's run passed every test of the suite.
"""
from pathlib import Path
from types import SimpleNamespace

from app.acceptance import suite
from tests.test_whitespace_is_tested_with_more_than_a_space import _a_suite

CAPTURED = Path(__file__).parent / "captured" / "an-acceptance-suite-naming-each-person-by-a-run-time-helper"
THE_STORED_SUITE = (CAPTURED / "test_workshops_api.py.txt").read_text(encoding="utf-8")
AC2 = "test_ac2_free_places_decrease_with_each_placed_sign_up_and_never_below_zero"
AC6 = "test_ac6_second_sign_up_by_same_person_for_same_workshop_is_refused_and_nothing_stored"


def _failed(*named):
    return SimpleNamespace(ran=True, report=SimpleNamespace(found=True, tests=[
        SimpleNamespace(name=name, outcome="failed", message=message) for name, message in named]))


def test_names_a_run_time_helper_makes_are_no_value_the_tests_share(tmp_path):
    _a_suite(tmp_path, THE_STORED_SUITE)

    found = suite.tests_that_make_what_other_tests_make(
        tmp_path, _failed((AC2, "AssertionError: assert 1 == 0"), (AC6, "assert 409 == 201")))

    assert found == []


def test_so_the_locked_suite_s_two_tests_are_not_ruled_unable_to_pass_for_it(tmp_path):
    _a_suite(tmp_path, THE_STORED_SUITE)

    cannot = suite.tests_that_cannot_pass(
        tmp_path, _failed((AC2, "AssertionError: assert 1 == 0"), (AC6, "assert 409 == 201")))

    assert [item for item in cannot if "which 6 other test(s) make theirs with too" in item] == []


FIXED_PER_RUN = '''
from datetime import date
from uuid import uuid4

RUN = uuid4().hex[:6]


def named(prefix):
    return f"{prefix}-{RUN}"


def labelled(prefix):
    trace = uuid4().hex
    print(trace)
    return prefix


def dated(prefix):
    return f"{prefix}-{date.today()}"


def test_ac1_signs_up(base_url):
    assert signup(base_url, named("alice"), "secret").status_code == 201


def test_ac2_signs_up_again(base_url):
    signup(base_url, named("alice"), "secret")


def test_ac3_signs_up_once_more(base_url):
    assert signup(base_url, labelled("bob"), "secret").status_code == 201


def test_ac4_and_again(base_url):
    signup(base_url, labelled("bob"), "secret")


def test_ac5_signs_up_today(base_url):
    assert signup(base_url, dated("carol"), "secret").status_code == 201


def test_ac6_signs_up_today_again(base_url):
    signup(base_url, dated("carol"), "secret")
'''


def test_a_helper_whose_result_is_the_same_on_every_call_still_shares_the_value(tmp_path):
    _a_suite(tmp_path, FIXED_PER_RUN)

    found = suite.tests_that_make_what_other_tests_make(
        tmp_path, _failed(("test_ac1_signs_up", "assert 409 == 201"), ("test_ac3_signs_up_once_more", "assert 409 == 201"),
                          ("test_ac5_signs_up_today", "assert 409 == 201")))

    assert [item.split("`")[1] for item in found] == [
        "test_ac1_signs_up", "test_ac3_signs_up_once_more", "test_ac5_signs_up_today"]


A_PAGE_SUITE = """
import { test, expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';

const unique = (prefix) => `${prefix}-${randomUUID().slice(0, 8)}`;

test('[AC-1] signs up', async ({ request }) => {
  const response = await signup(request, unique('alice'), 'secret');
  expect(response.status()).toBe(201);
});

test('[AC-2] signs up again', async ({ request }) => {
  await signup(request, unique('alice'), 'secret');
});
"""


def test_the_same_holds_for_a_helper_of_a_javascript_suite(tmp_path):
    suite_dir = tmp_path / "web" / "acceptance"
    suite_dir.mkdir(parents=True)
    (suite_dir / "run.json").write_text('{"command": ["run"], "report": "r.xml"}')
    (suite_dir / "signup.spec.js").write_text(A_PAGE_SUITE)
    (tmp_path / ".project-directory").write_text("web\n")

    found = suite.tests_that_make_what_other_tests_make(
        tmp_path, _failed(("[AC-1] signs up", "Expected: 201\nReceived: 409")))

    assert found == []
