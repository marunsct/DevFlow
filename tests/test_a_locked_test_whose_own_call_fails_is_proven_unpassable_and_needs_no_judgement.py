"""A locked test whose own code fails before it asks the product anything is proven unpassable by its failure.

Measured on one run: a test called its account helper with three arguments to a helper that takes two. It failed with a
TypeError in the test's own file in every round and re-plan of two sprints; the dispute named it wrong, the cap on
judged reclassifications was spent, and it stayed as it was while the fixers rewrote a product that was never asked.
"""
from __future__ import annotations

from pathlib import Path

from app.acceptance import suite

CALL = """base_url = 'http://127.0.0.1:35147'

    def test_signin_refuses_missing_or_empty_fields(base_url):
        username = unique_name("empty")
>       new_account(base_url, username, password)
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       TypeError: new_account() takes from 1 to 2 positional arguments but 3 were given

acceptance/test_signin.py:100: TypeError"""

PRODUCT = """>       assert response.status == 401
E       AssertionError: assert 200 == 401

acceptance/test_signin.py:44: AssertionError"""


def _suite(tmp_path: Path) -> Path:
    (tmp_path / "acceptance").mkdir()
    (tmp_path / "acceptance" / "helpers.py").write_text("def new_account(base_url, prefix='user'):\n    return 1\n")
    return tmp_path


def test_a_call_the_suites_helper_cannot_take_is_proven_by_the_failure(tmp_path):
    found = suite.what_the_failure_shows_of([("test_a", "AC-10", CALL)], _suite(tmp_path))

    assert [name for name, _ in found] == ["test_a"]
    assert "TypeError" in found[0][1]


def test_a_call_to_a_function_the_suite_does_not_define_is_the_products_to_answer(tmp_path):
    """A library product's own signature, called from a test, fails at the test's line all the same."""
    failure = CALL.replace("new_account()", "summarise()")

    assert suite.what_the_failure_shows_of([("test_lib", "AC-5", failure)], _suite(tmp_path)) == []


def test_an_undefined_name_in_the_test_is_proven_too(tmp_path):
    failure = "acceptance/test_x.py:9: NameError\nE       NameError: name 'helper' is not defined"

    assert suite.what_the_failure_shows_of([("test_b", "AC-1", failure)], _suite(tmp_path))


def test_a_failure_the_product_causes_is_not_proven_unpassable(tmp_path):
    assert suite.what_the_failure_shows_of([("test_c", "AC-2", PRODUCT), ("test_d", "AC-3", "")], _suite(tmp_path)) == []
