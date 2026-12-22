"""A unit test file that does not build is the first file a rewrite takes, even where a failing criterion was merged in.

Measured: a defect led by "the unit tests fail" said in its own words that a unit test file did not compile (a call
to a function that does not exist, at the test file's line 207), and a failing criterion of the locked suite was
merged into it. Every test file was then left out as "judged by the acceptance suite", every rewrite went to the
manifest and the product, three remediation attempts were spent, and the broken test file was set aside at release.

Where the test fails on what the product does, the old protection holds: the test is not rewritten until it passes.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.graph.engineering import SAME_PROBLEM_ELSEWHERE
from app.graph.rewritten_fixes import files_to_fix

TEST_FILE = "shop/tests/mode_test.rs"
MANIFEST = "shop/Cargo.toml"
CRITERION = f"{SAME_PROBLEM_ELSEWHERE}- [acceptance suite] [AC-8] A mode is read from its name - this does not work yet."


@pytest.fixture
def workspace(tmp_path):
    for name, text in {
        "shop/src/mode.rs": "pub enum Mode { Fast }\n",
        MANIFEST: "[package]\nname = \"shop\"\n",
        TEST_FILE: "#[test]\nfn reads_a_mode() { Mode::from_mode(\"fast\"); }\n",
    }.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    return tmp_path


def _fix(root, own_words: str) -> list[str]:
    defect = SimpleNamespace(description=f"The unit tests fail. It says:\n{own_words}{CRITERION}",
                             affected_files=[TEST_FILE, MANIFEST], actual_behavior="")
    return files_to_fix(defect, own_words, root, lambda path: True)


@pytest.mark.parametrize("own_words", [
    f"{TEST_FILE} line 207: no associated function or constant named `from_mode` found for enum `Mode`",
    "error[E0599]: no function or associated item named `from_mode` found for enum `Mode`\n"
    f"   --> /workspace/{TEST_FILE}:207:30",
    f"file /workspace/{TEST_FILE}, line 2\n  fn reads_a_mode(store)\nE       fixture 'store' not found",
], ids=["as the harness reports a compiler error", "as the compiler prints it", "as a runner that cannot set it up says"])
def test_a_unit_test_file_that_does_not_compile_is_rewritten_first(workspace, own_words):
    assert _fix(workspace, own_words)[0] == TEST_FILE


def test_a_unit_test_that_fails_on_what_the_product_does_is_still_left_out(workspace):
    found = _fix(workspace, f"{TEST_FILE}:12: assertion `left == right` failed\n  left: 404\n right: 201")

    assert TEST_FILE not in found
