"""A success line naming a path the release's tree lacks, which the product refuses by name, is unchecked, whatever
the product's words for it.

Measured on a dupes-cli release passing every hidden test: seven lines such as `command dupes photos -> exit 0` named
`photos`, the folder of duplicates the locked tests build in a temporary place. Run at release without it, the product
rightly answered `dupes: photos is not there` with exit 1 - words LF.2216's list did not hold - and each line was
reported as a broken contract. One more, `dupes photos --min-size BYTES -> exit 0`, gave the usage synopsis's metavar
as the value and got argparse's usage error, exit 2. The answers here are the product's own (`tests/captured/`).
A crash naming the missing path is unchecked too: without the fixture the line cannot be decided. A crash that names
no missing path, a path the tree has, output that does not name the path, no output, and a refusal that supplying the
path does not change all still fail the line.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.acceptance import interface_contract

CAPTURED = json.loads((Path(__file__).parent / "captured" /
                       "a-dupes-cli-contract-run-without-the-folder-its-tests-build.json").read_text(encoding="utf-8"))
TRACEBACK = (
    "Traceback (most recent call last):\n"
    '  File "/work/dupes/dupes/__main__.py", line 5, in <module>\n'
    "    sys.exit(main())\n"
    '  File "/work/dupes/dupes/scanner.py", line 31, in scan_folder\n'
    "    for entry in os.scandir(folder):\n"
    "FileNotFoundError: [Errno 2] No such file or directory: 'photos'\n"
)


def _the_product(tmp_path, without=None, with_it=None):
    """The product as it answered: by its arguments, and by whether `photos` is in its folder when it runs."""
    def run(argv, category, where):
        arguments = " ".join(argv[argv.index("dupes") + 1:])
        there = (tmp_path / "dupes" / "photos").exists()
        answers = (with_it or CAPTURED["answers_with_an_empty_folder"]) if there else \
            (without or CAPTURED["answers_without_the_folder"])
        return dict(answers[arguments])
    return run


def _release(tmp_path, line, runner, folders=()):
    (tmp_path / "dupes").mkdir(exist_ok=True)
    for name in folders:
        (tmp_path / "dupes" / name).mkdir(parents=True)
    checks, unreadable = interface_contract.parse([line])
    assert unreadable == []
    failed: list[str] = []
    unchecked: list[str] = []
    interface_contract._run_each_command(checks, "dupes", runner, failed, unchecked, root=tmp_path)
    return failed, unchecked


@pytest.mark.parametrize("line", CAPTURED["the_lines_reported_broken"])
def test_each_line_the_release_reported_broken_is_unchecked(tmp_path, line):
    failed, unchecked = _release(tmp_path, line, _the_product(tmp_path))

    assert failed == [] and len(unchecked) == 1
    assert ("`BYTES`" if "BYTES" in line else "`photos`") in unchecked[0]


def test_the_empty_folder_given_is_removed_after(tmp_path):
    _release(tmp_path, CAPTURED["the_lines_reported_broken"][1], _the_product(tmp_path))

    assert not (tmp_path / "dupes" / "photos").exists()


def test_a_folder_the_tree_has_under_the_path_stays_after(tmp_path):
    line = "AC-1 command dupes albums/photos -> exit 0"
    said = {"returncode": 1, "stdout": "", "stderr": "dupes: albums/photos is not there\n"}
    answered = {"albums/photos": said}

    _release(tmp_path, line, _the_product(tmp_path, without=answered, with_it=answered), folders=("albums",))

    assert (tmp_path / "dupes" / "albums").is_dir() and not (tmp_path / "dupes" / "albums" / "photos").exists()


def _refused(stderr, code=1):
    answer = {"returncode": code, "stdout": "", "stderr": stderr}
    return {"photos": answer, "photos --json": answer, "photos --min-size BYTES": answer}


@pytest.mark.parametrize("line", [CAPTURED["the_lines_reported_broken"][1], CAPTURED["the_lines_reported_broken"][5]])
def test_a_crash_naming_the_missing_path_leaves_the_line_unchecked(tmp_path, line):
    failed, unchecked = _release(tmp_path, line, _the_product(tmp_path, without=_refused(TRACEBACK)))

    assert failed == [] and len(unchecked) == 1 and "`photos`" in unchecked[0]


@pytest.mark.parametrize("line", [CAPTURED["the_lines_reported_broken"][1], CAPTURED["the_lines_reported_broken"][5]])
def test_a_crash_that_names_no_missing_path_still_fails_the_line(tmp_path, line):
    crash = TRACEBACK.replace("FileNotFoundError: [Errno 2] No such file or directory: 'photos'",
                              "ZeroDivisionError: division by zero")
    failed, unchecked = _release(tmp_path, line, _the_product(tmp_path, without=_refused(crash), with_it=_refused(crash)))

    assert unchecked == [] and len(failed) == 1


@pytest.mark.parametrize("stderr", ["", "dupes: out of memory\n"])
def test_a_refusal_that_does_not_name_the_path_still_fails_the_line(tmp_path, stderr):
    failed, unchecked = _release(tmp_path, CAPTURED["the_lines_reported_broken"][1],
                                 _the_product(tmp_path, without=_refused(stderr)))

    assert unchecked == [] and len(failed) == 1 and "it exited 1" in failed[0]


def test_a_path_the_tree_has_still_fails_the_line(tmp_path):
    said = _refused("dupes: photos: permission denied\n")

    failed, unchecked = _release(tmp_path, CAPTURED["the_lines_reported_broken"][1],
                                 _the_product(tmp_path, without=said, with_it=said), folders=("photos",))

    assert unchecked == [] and len(failed) == 1


def test_a_refusal_naming_the_path_that_supplying_it_does_not_change_still_fails_the_line(tmp_path):
    said = _refused("dupes: photos: the index database is locked\n")

    failed, unchecked = _release(tmp_path, CAPTURED["the_lines_reported_broken"][1],
                                 _the_product(tmp_path, without=said, with_it=said))

    assert unchecked == [] and len(failed) == 1 and "it exited 1" in failed[0]
