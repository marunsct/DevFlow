"""Capability tests for dupes-cli (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. The program is found and its report read as for the hidden tests (`conftest.py`, unchanged).
Proven both ways by `scripts/bench/check_added_tests.py dupes-cli` (`capability-breaks.json`).
"""

import os
import subprocess
import sys

from conftest import blob, command, groups, make, report_json, run, same_size, sets, shows_size, space


def test_copies_many_folders_deep_are_found(tmp_path):
    """The hidden set nests two folders deep; a walk that stops a level or two down passes it.

    Brief: "looks through a folder, including all the folders inside it"
    """
    make(tmp_path, {"top.jpg": blob("deep", 1400), "a/b/c/d/e/f/bottom.jpg": blob("deep", 1400),
                    "a/b/c/middle.jpg": blob("deep", 1400), "a/b/c/d/e/f/g/h/only.jpg": blob("only", 1400),
                    "x/y/z/w/v/one.png": blob("pair", 800), "q/r/s/t/u/two.png": blob("pair", 800)})
    found = sets(groups(report_json(tmp_path), tmp_path))
    assert sorted(found, key=len) == [frozenset({"x/y/z/w/v/one.png", "q/r/s/t/u/two.png"}),
                                      frozenset({"top.jpg", "a/b/c/d/e/f/bottom.jpg", "a/b/c/middle.jpg"})], found


def _ordering_folder(tmp_path):
    """Four groups whose order by wasted space differs from their order by file size, by group size and by count:
    `four` wastes 3000, `big` 2800, `mid` 2500, `three` 2400."""
    return make(tmp_path, {**{f"four/{n}.jpg": blob("four", 1000) for n in range(4)},
                           "big/1.mov": blob("big", 2800), "big/2.mov": blob("big", 2800),
                           "mid/1.mov": blob("mid", 2500), "mid/2.mov": blob("mid", 2500),
                           **{f"three/{n}.jpg": blob("three", 1200) for n in range(3)}})


def test_groups_are_ordered_by_the_space_they_waste_not_by_file_size_or_count(tmp_path):
    """The hidden set's order is also the order by file size and by group size; here only the space wasted gives it.

    Brief: "the group that wastes the most space first"
    """
    _ordering_folder(tmp_path)
    found = [sorted(g)[0].split("/")[0] for g in groups(report_json(tmp_path), tmp_path)]
    assert found == ["four", "big", "mid", "three"], found


def test_the_readable_report_puts_the_group_wasting_the_most_space_first(tmp_path):
    """The hidden set checks the order in the JSON only.

    Brief: "It should print each group of identical files together, the group that wastes the most space first"
    """
    _ordering_folder(tmp_path)
    done = run("photos", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    first = {name: done.stdout.find(f"{name}/") for name in ("four", "big", "mid", "three")}
    assert all(at >= 0 for at in first.values()), done.stdout
    assert sorted(first, key=first.get) == ["four", "big", "mid", "three"], done.stdout


def test_the_readable_report_prints_each_group_together(tmp_path):
    """A report listing every copy by path, each marked with its group, names them all but not together.

    Brief: "It should print each group of identical files together"
    """
    make(tmp_path, {"a/1.jpg": blob("red", 2000), "b/1.jpg": blob("blue", 1500), "c/1.jpg": blob("red", 2000),
                    "d/1.jpg": blob("blue", 1500), "e/1.jpg": blob("red", 2000), "f/1.jpg": blob("blue", 1500)})
    done = run("photos", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    places = {path: done.stdout.find(path) for path in ("a/1.jpg", "b/1.jpg", "c/1.jpg", "d/1.jpg", "e/1.jpg",
                                                        "f/1.jpg")}
    assert all(at >= 0 for at in places.values()), done.stdout
    red = [places[p] for p in ("a/1.jpg", "c/1.jpg", "e/1.jpg")]
    blue = [places[p] for p in ("b/1.jpg", "d/1.jpg", "f/1.jpg")]
    assert max(red) < min(blue) or max(blue) < min(red), done.stdout


def test_the_readable_report_ends_with_the_space_to_get_back(tmp_path):
    """The hidden readable test has one pair, whose space to get back is also its file size, anywhere in the report.

    Brief: "and at the end how much space I would get back by keeping just one file of every group"
    """
    make(tmp_path, {"x/1.jpg": blob("x", 1000), "x/2.jpg": blob("x", 1000), "x/3.jpg": blob("x", 1000),
                    "y/1.jpg": blob("y", 700), "y/2.jpg": blob("y", 700), "z.jpg": blob("z", 9000)})
    done = run("photos", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    last = max(done.stdout.rfind(p) + len(p) for p in ("x/1.jpg", "x/2.jpg", "x/3.jpg", "y/1.jpg", "y/2.jpg"))
    assert shows_size(done.stdout[last:], 2 * 1000 + 700), done.stdout


def test_big_files_alike_but_in_their_middle_are_not_copies(tmp_path):
    """The quality set changes the last byte; a check of size, start and end only passes it.

    Brief: "Two files are only copies when their contents are exactly the same"
    """
    video = blob("film", 3 * 1024 * 1024 + 5)
    middle = len(video) // 2
    make(tmp_path, {"cam/film.mp4": video, "phone/film.mp4": video,
                    "edit/film.mp4": video[:middle] + bytes([video[middle] ^ 1]) + video[middle + 1:]})
    found = sets(groups(report_json(tmp_path), tmp_path))
    assert found == [frozenset({"cam/film.mp4", "phone/film.mp4"})], found


def test_empty_files_do_not_count_with_a_minimum_size_of_zero(tmp_path):
    """Leaving empty files out only through a default minimum size of one byte lets them back in with `--min-size 0`.

    Brief: "Empty files don't count."
    """
    make(tmp_path, {"empty1.txt": b"", "sub/empty2.txt": b"", "a.png": blob("png", 1500), "b.png": blob("png", 1500)})
    found = sets(groups(report_json(tmp_path, "--min-size", "0"), tmp_path))
    assert found == [frozenset({"a.png", "b.png"})], found


def test_files_skipped_by_min_size_add_nothing_to_the_space_to_get_back(tmp_path):
    """The hidden set checks the groups under `--min-size`, not the space summed over them.

    Brief: "With `--min-size` and a number of bytes it should skip files smaller than that"
    """
    make(tmp_path, {"tiny/1.txt": blob("tiny", 400), "tiny/2.txt": blob("tiny", 400), "tiny/3.txt": blob("tiny", 400),
                    "large/1.mp4": blob("large", 6000), "large/2.mp4": blob("large", 6000)})
    found = space(report_json(tmp_path, "--min-size", "1000"))
    assert same_size(found, 6000), found


def test_the_json_holds_the_same_result_as_the_readable_report(tmp_path):
    """With `--min-size`, the JSON's copies are the readable report's copies, and the space to get back agrees.

    Brief: "with `--json` it should print the same result as JSON"
    """
    make(tmp_path, {"tiny/1.txt": blob("tiny", 300), "tiny/2.txt": blob("tiny", 300),
                    "large/1.mp4": blob("large", 5000), "large/2.mp4": blob("large", 5000),
                    "mid/1.jpg": blob("mid", 2000), "mid/2.jpg": blob("mid", 2000), "mid/3.jpg": blob("mid", 2000)})
    doc = report_json(tmp_path, "--min-size", "1000")
    readable = run("photos", "--min-size", "1000", cwd=tmp_path)
    assert readable.returncode == 0, (readable.stderr + readable.stdout)[-800:]
    named = {p for g in groups(doc, tmp_path) for p in g}
    assert named == {"large/1.mp4", "large/2.mp4", "mid/1.jpg", "mid/2.jpg", "mid/3.jpg"}, named
    assert all(p in readable.stdout for p in named), readable.stdout
    assert "tiny/" not in readable.stdout, readable.stdout
    assert same_size(space(doc), 5000 + 2 * 2000)
    assert shows_size(readable.stdout, 5000 + 2 * 2000), readable.stdout


_PEAK = """
import resource, subprocess, sys
done = subprocess.run(sys.argv[2:], cwd=sys.argv[1], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
print(done.returncode, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
"""


def test_big_files_are_not_read_into_memory_whole(tmp_path):
    """Two copies of 600 MB (sparse, so they take no disk) are compared with the program's peak memory held under
    256 MB, which reading either file whole cannot meet.

    Brief: "please don't read whole files into memory at once"
    """
    folder = make(tmp_path, {"small.txt": b"x"})
    size = 600 * 1024 * 1024
    for name in ("video.mov", "backup/video.mov"):
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as handle:
            handle.truncate(size)
    path = os.pathsep.join(str(p) for p in (os.environ["PRODUCT_DIR"], os.path.join(os.environ["PRODUCT_DIR"], "src"))
                           if os.path.isdir(p))
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in (path, os.environ.get("PYTHONPATH", "")) if p),
           "NO_COLOR": "1", "PYTHONIOENCODING": "utf-8"}
    done = subprocess.run([sys.executable, "-c", _PEAK, str(tmp_path), *command(), "photos", "--json"],
                          capture_output=True, text=True, timeout=600, env=env)
    code, peak_kb = (int(n) for n in done.stdout.split())
    assert code == 0, done.stderr[-800:]
    assert peak_kb * (1 if sys.platform != "darwin" else 1 / 1024) < 256 * 1024, f"peak memory {peak_kb} kB"
