"""Quality tests for the dupes-cli benchmark (held out): the brief held to its edges, scored apart from the hidden
tests. The program is found and its report read as for the hidden tests (`conftest.py`)."""

from conftest import a_stack_trace, blob, groups, make, report_json, run, sets, space_of


def test_big_files_differing_only_in_their_last_byte_are_not_copies(tmp_path):
    video = blob("video", 3 * 1024 * 1024 + 17)
    make(tmp_path, {"cam/clip.mp4": video, "phone/clip.mp4": video,
                    "edit/clip.mp4": video[:-1] + bytes([video[-1] ^ 1])})
    found = sets(groups(report_json(tmp_path), tmp_path))
    assert found == [frozenset({"cam/clip.mp4", "phone/clip.mp4"})], found


def test_names_with_spaces_and_any_script_are_reported_as_written(tmp_path):
    make(tmp_path, {"Été 2019/plage à Nice.jpg": blob("nice", 1300), "家族/海 の 写真.jpg": blob("nice", 1300)})
    found = sets(groups(report_json(tmp_path), tmp_path))
    assert found == [frozenset({"Été 2019/plage à Nice.jpg", "家族/海 の 写真.jpg"})], found


def test_a_folder_without_copies_reports_no_groups_and_nothing_to_get_back(tmp_path):
    make(tmp_path, {"a.jpg": blob("a", 1000), "b/b.jpg": blob("b", 1000), "c.txt": b""})
    doc = report_json(tmp_path)
    assert groups(doc, tmp_path) == []
    assert space_of(doc) in (None, 0)


def test_a_file_of_exactly_the_minimum_size_is_looked_at(tmp_path):
    make(tmp_path, {"edge/1.dat": blob("edge", 1000), "edge/2.dat": blob("edge", 1000),
                    "under/1.dat": blob("under", 999), "under/2.dat": blob("under", 999)})
    found = sets(groups(report_json(tmp_path, "--min-size", "1000"), tmp_path))
    assert found == [frozenset({"edge/1.dat", "edge/2.dat"})], found


def test_a_minimum_size_that_is_not_a_number_is_a_short_error(tmp_path):
    make(tmp_path, {"a.jpg": blob("a", 100), "b.jpg": blob("a", 100)})
    done = run("photos", "--min-size", "big", cwd=tmp_path)
    said = done.stderr + done.stdout
    assert done.returncode != 0, said[-300:]
    assert said.strip() and not a_stack_trace(said), said[-800:]
