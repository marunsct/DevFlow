"""The design rule that makes a headless test suite affordable.

Several runs of the same brief paid for its absence: the app entry point touched
the DOM at module scope, so nothing in it could be imported by a test. See
`app.agents.testability` for what each run spent.

The rule is in two parts. The principles hold in every language and stay in
`TESTABILITY_RULE`, which every specialist reads. The concrete tools, globals
and file conventions of one stack live in that stack's seed row in
`app.plugins.seed`, and reach an agent only when its run's stack names them -
so an agent building a Go service is not told how to configure a browser.
"""

from __future__ import annotations

import re

import pytest

from app.agents.testability import TESTABILITY_RULE
from app.plugins.seed import SEED_INSTRUCTIONS


def _flat(text: str) -> str:
    """Prompt text wraps; wording assertions must not depend on where."""
    return " ".join(text.split())


PAGE = _flat(SEED_INSTRUCTIONS["html"])
JAVASCRIPT = _flat(SEED_INSTRUCTIONS["javascript"] + "\n" + SEED_INSTRUCTIONS["javascript:setup"])
RULE = _flat(TESTABILITY_RULE)


@pytest.mark.parametrize(
    "name",
    ["Playwright", "npm", "node --test", "package.json", "jsdom", "document", "window",
     "localStorage", "<script>", ".mjs", "doesNotThrow", "typeof"],
)
def test_the_rule_names_no_one_stack_s_tools(name: str) -> None:
    """Those belong in the seed row of the stack they describe."""
    assert name not in TESTABILITY_RULE


@pytest.mark.parametrize(
    "said",
    [
        # Where the stack's tools are named.
        "FRAMEWORK CAPABILITIES",
        # The thing that breaks a headless test.
        "does its I/O while it is being loaded",
        "guarded so that importing the module does not run it",
        "EXPORT the pure functions",
        "a copy passes whatever your code does",
        # A specification once ruled out modules to honour "no external dependencies" and then asked for a test
        # command - a runner can only test what it can import, and the language's own modules install nothing.
        "A MODULE SYSTEM IS NOT AN EXTERNAL DEPENDENCY",
        "installs nothing and adds no package",
        "a test runner can only test what it can import",
        "THE LOGIC MUST LIVE IN A FILE A TEST CAN OPEN",
        "cannot be imported by any runner",
        # The copy that imports the module anyway.
        "CALL THE FUNCTION YOU IMPORTED",
        "only checks that a name exists has not tested it",
        "CHANGE THE FUNCTION, NOT THE TEST",
        # A save function once passed a whole suite with its body replaced.
        "IT DID NOT THROW",
        "would any test fail",
        "WHERE THE PRODUCT RUNS IS NOT WHERE THE TESTS RUN",
        "The runtime the tests need is the developer's",
    ],
)
def test_the_rule_says_it(said: str) -> None:
    assert said in RULE


def test_every_specialist_that_writes_code_is_given_the_rule() -> None:
    """Not the one role that happened to hit it."""
    from app.agents.specialists import _ROLE_DESCRIPTIONS, _system_prompt

    missing = [
        role.value if hasattr(role, "value") else str(role)
        for role in _ROLE_DESCRIPTIONS
        if RULE not in _flat(_system_prompt(role))
    ]

    assert not missing, f"specialists without the testability rule: {missing}"


def test_the_architect_designs_against_it_too() -> None:
    from app.agents.principal_architect import _SYSTEM_PROMPT

    assert RULE in _flat(_SYSTEM_PROMPT)


@pytest.mark.parametrize(
    "said",
    [
        # The globals that break an import.
        "document", "window", "localStorage",
        # The guarded bootstrap.
        "typeof document !== 'undefined'",
        "bare `init();` at the end of the file is the whole problem",
        # Logic in a script tag is unreachable.
        "`<script>` tag",
        "no runner can import it",
        "Playwright",
        # One run's `test_round_1` spent its whole call budget on ten failing Playwright tests: its helper cleared
        # `localStorage` in `page.addInitScript`, which runs again on `page.reload()`, so every persistence test
        # erased what it was about to check.
        "addInitScript", "reloads included", "fresh browser context",
        # The same round: `toBeVisible()` on an empty placeholder `<div>` failed with "unexpected value hidden".
        "toBeVisible()", "toBeAttached()",
    ],
)
def test_the_page_stack_s_guidance_says_it(said: str) -> None:
    assert said in PAGE


def test_the_page_stack_s_setup_names_the_browser_runner_s_traps() -> None:
    setup = _flat(SEED_INSTRUCTIONS["html:setup"])
    assert "--reporter=tap" in setup
    assert "file://" in setup and "webServer" in setup


@pytest.mark.parametrize("framework", ["react", "vue", "angular", "nextjs"])
def test_every_page_framework_carries_the_guarded_bootstrap(framework: str) -> None:
    assert "typeof document !== 'undefined'" in SEED_INSTRUCTIONS[framework]


@pytest.mark.parametrize(
    "said",
    [
        # One run declared `"test": "vitest"`, which never exits.
        "`vitest run`", "MUST EXIT",
        "IF YOU USE `export`, DECLARE IT", '{"type": "module"}',
        "MUST SAY HOW TO RUN THE TESTS", "missing script: test",
        "doesNotThrow",
    ],
)
def test_the_javascript_guidance_says_it(said: str) -> None:
    assert said in JAVASCRIPT


def test_the_weak_assertion_is_named_in_javascript_s_own_syntax() -> None:
    assert re.search(r"typeof mod\.\w+ === 'function'", JAVASCRIPT)


@pytest.mark.parametrize("language", ["typescript", "node"])
def test_javascript_s_relatives_carry_the_module_declaration(language: str) -> None:
    assert "IF YOU USE `export`, DECLARE IT" in SEED_INSTRUCTIONS[language + ":setup"]
