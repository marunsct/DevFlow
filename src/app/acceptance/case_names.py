"""A test name in a test case is one every language can write as an identifier.

The specification names each test with the criterion it proves, and a
criterion id carries a hyphen: one specification named a case
`test_AC-2_json_mode_...`. The name went into the testing work order as
written, the model wrote `def test_AC-2_...`, and the write guard refused the
file as unparseable - again and again, nineteen times on one run. A hyphen is
part of an identifier in no language the harness builds in; an underscore is
in all of them, and the criterion is still read from `test_AC_2_...`
(`junit.TAG`).

Only a name shaped as an identifier changes: a word that starts `test_`,
`test` and a capital or digit, or `Test`, made of letters, digits, `_` and
`-`. A path or file name (`tests/x`, `test-helpers.js`), a title in quotes, a
word such as "test-driven" and the criterion's own label ("AC-2 - ...") are
left as written.
"""

from __future__ import annotations

import re
from typing import Any

#: A test name shaped as an identifier with a hyphen in it. Not inside a
#: path, a hyphenated word or a quoted title; not followed by a path or an
#: extension.
_HYPHENATED_TEST_NAME = re.compile(
    r"(?<![\w\-/.\"'])"
    r"((?:test|Test|TEST)(?:_|(?=[A-Z0-9]))[\w]*(?:-[\w]+)+)"
    r"(?![\w\-/]|\.\w)"
)


def as_identifiers(text: str) -> str:
    """`text` with each hyphenated test name written with underscores instead."""
    return _HYPHENATED_TEST_NAME.sub(lambda match: match.group(1).replace("-", "_"), text)


def with_test_names_as_identifiers(value: Any) -> Any:
    """A list of test cases with their test names as identifiers; anything else unchanged. Never raises."""
    if not isinstance(value, list):
        return value
    return [as_identifiers(item) if isinstance(item, str) else item for item in value]
