"""A project setup proves that the runners work, not that the product does.

Measured: a setup's own smoke tests asked for one of the brief's routes, the setup stage then wrote every route, and
the acceptance suite passed before any sprint. The authors were told nothing was built and to make each test fail.
"""
import re
from types import SimpleNamespace

from app.acceptance import suite
from app.stacks import custom_setup

BANNED = re.compile(r"\b(tasks?|to-dos?|todos?|buttons?|click|checkbox)\b", re.IGNORECASE)


def _paragraph_with(text, words):
    [found] = [part for part in re.split(r"\n(?=\d\. |\n)", text) if words in part]
    return found


def test_the_setup_s_smoke_tests_ask_for_nothing_the_brief_describes():
    request = custom_setup.build_setup_request("shop-service", {"language": "TypeScript"}, "http_api")
    text = " ".join(_paragraph_with(request["messages"][-1]["content"], "pass on the project").split())

    assert "never for a behaviour the brief describes" in text
    assert not BANNED.search(text)


def test_an_author_keeps_a_right_test_of_behaviour_the_setup_already_wrote():
    passing = SimpleNamespace(ran=True, report=SimpleNamespace(tests=[
        SimpleNamespace(name=f"[AC-{n}] reads", outcome="passed") for n in range(1, 6)]))

    [finding] = suite.tests_that_pass_before_the_product(passing, nothing_built=True)

    assert "nothing of the product is built" not in finding
    assert "the project's setup already wrote that behaviour" in finding and "keep it as it is" in finding
    assert not BANNED.search(finding.replace("[AC-", "").replace("] reads", ""))
