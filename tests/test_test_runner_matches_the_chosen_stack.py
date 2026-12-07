"""A test runner installed over the one the stack chose is a finding.

Measured on one run. `stack_selector` chose "Custom JS assert tests",
reasoning "no node test runners available, avoiding large dependencies".
`specialist_ui_ux_0` installed jest anyway and spent four `npm test` calls on
`TextEncoder is not defined` - a jsdom failure belonging to the runner it had
just added, which the chosen approach could not have reached.
"""

import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from app.analysis.integration_checks import (
    _a_test_runner_the_stack_did_not_choose,
    _severity_of,
)


@dataclass
class Stack:
    testing_framework: str = ""
    database: str = ""
    language: str = ""
    framework: str = ""


def _project(tmp_path: Path, manifest: dict | str) -> tuple[list[Path], Path]:
    text = manifest if isinstance(manifest, str) else json.dumps(manifest)
    (tmp_path / "package.json").write_text(text, encoding="utf-8")
    return [tmp_path / "package.json"], tmp_path


JEST = {"devDependencies": {"jest": "^29.5.0"}}


def test_the_measured_case_is_named_as_breaking_the_suite(tmp_path):
    files, root = _project(tmp_path, JEST)

    found = _a_test_runner_the_stack_did_not_choose(
        files, root, Stack(testing_framework="Custom JS assert tests")
    )

    assert len(found) == 1
    assert "installs 'jest'" in found[0]
    assert "Custom JS assert tests" in found[0]
    assert _severity_of(found[0]) == "BREAKS"


@pytest.mark.parametrize(
    ("manifest", "stack"),
    [
        (JEST, Stack(testing_framework="Jest")),  # the runner the stack chose
        (JEST, Stack()),  # nothing was chosen, so nothing was overruled
        (JEST, None),  # no stack at all
        ({"dependencies": {"lodash": "^4.0.0"}}, Stack(testing_framework="node --test")),  # not a test runner
        ({"devDependencies": {"vitest": "^1.0.0"}}, Stack(testing_framework="Vite test runner")),  # its own spelling
        ("{not json", Stack(testing_framework="node --test")),  # a manifest that will not parse
    ],
    ids=["chosen", "none-named", "no-stack", "not-a-runner", "vitest-spelling", "unparsable"],
)
def test_what_the_stack_allows_is_silent(tmp_path, manifest, stack):
    files, root = _project(tmp_path, manifest)

    assert _a_test_runner_the_stack_did_not_choose(files, root, stack) == []


def test_the_check_is_named_in_what_the_reviewer_is_told_was_checked():
    from app.analysis.integration_checks import _CHECKS

    assert any("test runner" in description for description, _ in _CHECKS)
