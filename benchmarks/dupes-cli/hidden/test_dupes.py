"""Hidden acceptance tests for the dupes-cli benchmark (held out), written from brief.md's prose alone.

The brief gives the command (`dupes <folder>`) and the options `--min-size` and `--json`; `conftest.py` finds the
program and reads its report in any of the usual shapes. Every test makes a folder of its own.
"""

import json

from conftest import (a_stack_trace, blob, groups, make, report_json, run, same_size, sets, shows_size, snapshot,
                      space)


def test_the_readable_report_shows_the_copies_together_and_the_space_to_get_back(tmp_path):
    make(tmp_path, {"2019/beach.jpg": blob("beach", 4321), "backup/phone/IMG_0042.jpg": blob("beach", 4321),
                    "2019/dunes.jpg": blob("dunes", 2500)})
    done = run("photos", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    try:
        parsed = json.loads(done.stdout)
    except ValueError:
        parsed = None
    assert not isinstance(parsed, (dict, list)), "the default report is JSON, not one to read"
    assert "2019/beach.jpg" in done.stdout and "phone/IMG_0042.jpg" in done.stdout, done.stdout
    assert shows_size(done.stdout, 4321), done.stdout


def test_copies_in_different_folders_are_one_group_whatever_their_names(tmp_path):
    make(tmp_path, {"camera/a.jpg": blob("party", 3000), "phone/backup/party.jpeg": blob("party", 3000),
                    "mail/attachment(1).jpg": blob("party", 3000), "camera/b.jpg": blob("cake", 1800),
                    "phone/cake copy.jpg": blob("cake", 1800), "camera/c.jpg": blob("alone", 900)})
    found = sets(groups(report_json(tmp_path), tmp_path))
    assert sorted(found, key=len) == [frozenset({"camera/b.jpg", "phone/cake copy.jpg"}),
                                      frozenset({"camera/a.jpg", "phone/backup/party.jpeg",
                                                 "mail/attachment(1).jpg"})], found


def test_the_same_name_with_other_contents_is_not_a_copy(tmp_path):
    make(tmp_path, {"2020/notes.txt": "pack the tent\n", "2021/notes.txt": "pack the kayak\n",
                    "2020/list.txt": "pack the tent\n"})
    found = sets(groups(report_json(tmp_path), tmp_path))
    assert found == [frozenset({"2020/notes.txt", "2020/list.txt"})], found


def test_the_same_size_with_other_contents_is_not_a_copy(tmp_path):
    make(tmp_path, {"one.bin": blob("one", 2048), "two.bin": blob("two", 2048), "three.bin": blob("one", 2048)})
    found = sets(groups(report_json(tmp_path), tmp_path))
    assert found == [frozenset({"one.bin", "three.bin"})], found


def test_empty_files_do_not_count(tmp_path):
    make(tmp_path, {"empty1.txt": b"", "sub/empty2.txt": b"", "sub/empty3.log": b"",
                    "a.png": blob("png", 1500), "b.png": blob("png", 1500)})
    found = sets(groups(report_json(tmp_path), tmp_path))
    assert found == [frozenset({"a.png", "b.png"})], found


def test_the_group_wasting_the_most_space_comes_first(tmp_path):
    make(tmp_path, {"small/1.jpg": blob("small", 300), "small/2.jpg": blob("small", 300),
                    "many/1.jpg": blob("many", 1000), "many/2.jpg": blob("many", 1000), "many/3.jpg": blob("many", 1000),
                    "big/1.mov": blob("big", 5000), "big/2.mov": blob("big", 5000)})
    found = [sorted(g)[0].split("/")[0] for g in groups(report_json(tmp_path), tmp_path)]
    assert found == ["big", "many", "small"], found


def test_the_space_to_get_back_keeps_one_file_of_every_group(tmp_path):
    make(tmp_path, {"x/1.jpg": blob("x", 1000), "x/2.jpg": blob("x", 1000), "x/3.jpg": blob("x", 1000),
                    "y/1.jpg": blob("y", 700), "y/2.jpg": blob("y", 700), "z.jpg": blob("z", 9000)})
    found = space(report_json(tmp_path))
    assert same_size(found, 2 * 1000 + 700), found


def test_min_size_skips_smaller_files(tmp_path):
    make(tmp_path, {"tiny/1.txt": blob("tiny", 50), "tiny/2.txt": blob("tiny", 50),
                    "large/1.mp4": blob("large", 6000), "large/2.mp4": blob("large", 6000)})
    found = sets(groups(report_json(tmp_path, "--min-size", "1000"), tmp_path))
    assert found == [frozenset({"large/1.mp4", "large/2.mp4"})], found
    assert len(groups(report_json(tmp_path), tmp_path)) == 2


def test_nothing_in_the_folder_is_changed_or_removed(tmp_path):
    folder = make(tmp_path, {"a/1.jpg": blob("same", 1200), "b/1.jpg": blob("same", 1200),
                             "c/2.jpg": blob("same", 1200), "d/other.jpg": blob("other", 800)})
    before = snapshot(folder)
    for options in ((), ("--json",), ("--min-size", "100")):
        done = run("photos", *options, cwd=tmp_path)
        assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    assert snapshot(folder) == before


def test_a_folder_that_is_not_there_is_a_short_error_and_a_failing_exit(tmp_path):
    done = run(str(tmp_path / "no-such-folder"), cwd=tmp_path)
    said = done.stderr + done.stdout
    assert done.returncode != 0
    assert said.strip(), "no message"
    assert not a_stack_trace(said), said[-800:]
