r"""Two ways a test file reports something other than the truth about the code.

Both measured on one run, on the same file, within one hour.

It was first written as its whole suite, 164 bytes:

    import assert from 'node:assert';
    import { test } from 'node:test';
    import './main.js';
    test('main.js loads without error', () => {
      // no assertions needed
    });

`node --test` reports "# pass 1  # fail 0". `assert` is imported and never
called. The file imports the project, so `tests_nothing_of_the_project` is
satisfied; it runs, so `undiscoverable_test` is; it passes, so every gate that
asks whether the tests pass is too.

Rewritten with four real tests, it then imported the wrong module - first
`import assert from 'node:test'`, then `import { test, assert } from
'node:test'` - and every case threw before asserting anything. A third spelling,
`t.ok(...)` on the test context, cost another run 35 model calls: verified in the
run image on Node 20.20.2, `t.ok` and `t.equal` are undefined and `t.assert` is an object.
"""

import pytest

from app.analysis.test_discovery import (
    a_test_that_asserts_nothing,
    assertions_called_on_the_test_module,
)

VACUOUS = (
    "import assert from 'node:assert';\n"
    "import { test } from 'node:test';\n"
    "import './main.js';\n\n"
    "test('main.js loads without error', () => {\n"
    "  // no assertions needed\n"
    "});\n"
)

REAL = (
    "import { test } from 'node:test';\n"
    "import assert from 'node:assert';\n"
    "import { addTask } from './main.js';\n\n"
    "test('addTask appends a task', () => {\n"
    "  assert.strictEqual(addTask('x').length, 1);\n"
    "});\n"
)


# --- a suite that cannot fail --------------------------------------------


def test_the_measured_vacuous_suite_is_reported():
    problem = a_test_that_asserts_nothing("main.test.js", VACUOUS)

    assert problem is not None
    assert "cannot fail" in problem
    assert "main.js loads without error" in problem


@pytest.mark.parametrize(("name", "source"), [
    ("main.test.js", REAL),
    *[("a.test.js", f"import {{ test }} from 'node:test';\ntest('a', () => {{ {body} }});\n") for body in (
        "expect(add(1, 2)).toBe(3);", "assert.ok(x);", "should.equal(a, b);", "if (!x) throw new Error('nope');",
        "strictEqual(a, b);", "await assert.rejects(fn);",
    )],
    # No test cases registered: a helper beside the suite has nothing that cannot fail.
    ("helpers.test.js", "export const make = () => ({});"),
    # An application module calling a function named `test` is not a suite.
    ("main.js", VACUOUS),
])
def test_a_file_with_assertions_or_with_no_test_is_silent(name, source):
    assert a_test_that_asserts_nothing(name, source) is None


# --- assertions called on the test module or the test context ------------


@pytest.mark.parametrize(("source", "says"), [
    ("import assert from 'node:test';\nassert.test('a', () => { assert.strictEqual(1, 1); });\n", ["node:assert"]),
    ("import { test, assert } from 'node:test';\ntest('a', () => assert.strictEqual(1, 1));\n",
     ["does not export it", "undefined"]),
    ("const assert = require('node:test');\nassert.ok(1);\n", []),
    ("import { test } from 'node:test';\ntest('a', (t) => { t.ok(x); });\n", ["t.assert.ok(...)", "undefined"]),
    ("import { test } from 'node:test';\ntest('a', async (ctx) => { ctx.strictEqual(1, 1); });\n", []),
], ids=["default-import", "named-import", "require", "context", "async-context"])
def test_an_assertion_called_on_what_does_not_define_it_is_reported(source, says):
    problem = assertions_called_on_the_test_module("main.test.js", source)

    assert problem is not None
    for words in says:
        assert words in problem


@pytest.mark.parametrize("source", [
    REAL,
    *[f"{line}\nimport assert from 'node:assert';\nassert.ok(1);\n" for line in (
        "import { test, describe, it, beforeEach } from 'node:test';",
        "import { test as t } from 'node:test';",
        "import test from 'node:test';",
        "import test, { describe } from 'node:test';",
    )],
    *[f"import {{ test }} from 'node:test';\nimport assert from 'node:assert';\n{line}\n" for line in (
        "test('a', (t) => { t.assert.ok(x); });",
        "test('a', (t) => { t.diagnostic('note'); });",
        "test('a', (t) => { t.skip(); });",
        "test('a', (t) => { t.plan(2); });",
        "test('a', () => { assert.ok(1); });",
    )],
])
def test_legitimate_imports_and_context_methods_are_silent(source):
    assert assertions_called_on_the_test_module("main.test.js", source) is None


# --- both reach a reviewer ------------------------------------------------


def test_both_are_blocking_findings_the_reviewer_is_told_were_checked():
    from app.analysis.integration_checks import _CHECKS, _severity_of

    assert _severity_of(a_test_that_asserts_nothing("main.test.js", VACUOUS)) == "BREAKS"
    source = "import { test, assert } from 'node:test';\ntest('a', () => assert.ok(1));\n"
    assert _severity_of(assertions_called_on_the_test_module("a.test.js", source)) == "BREAKS"
    assert any("cannot fail" in description for description, _ in _CHECKS)
