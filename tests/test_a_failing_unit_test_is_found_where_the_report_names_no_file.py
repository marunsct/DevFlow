"""The file of a failing unit test, where the runner's report names a package or an assembly and no file (LF.2618).

Measured on a fully right service released as "not deliverable": its report named the package, and the package's name is
the compiled program's too. No file was found for the one failing test, so it was neither given its one fix nor set
aside at release. Over the stored reports of two stacks, 166 of 190 tests had no file, or the program as their file.
"""
from __future__ import annotations

import pytest

from app.graph import unit_test_one_fix, unit_test_quarantine, unit_test_skip_marks
from app.stacks import contract, pack_named

GO_TEST = """package notes_api

import "testing"

func TestWrongMethodIsRefused(t *testing.T) {
	t.Fatalf("PATCH /notes answered 404, want 405")
}

func TestCreateAnswers201(t *testing.T) {}
"""
FAILING = "notes_api › notes_api › TestWrongMethodIsRefused"
PASSING = "notes_api › notes_api › TestCreateAnswers201"


@pytest.fixture
def product(tmp_path, monkeypatch):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    contract.write(tmp_path, pack_named("go-http-api"), "notes-api", "Notes")
    folder = tmp_path / "notes-api"
    folder.mkdir(exist_ok=True)
    (folder / "notes_api").write_bytes(b"\x7fELF")
    (folder / "server_test.go").write_text(GO_TEST)
    (folder / "store_test.go").write_text("package notes_api\n\n// beside TestWrongMethodIsRefused\nfunc TestStoreSaves(t *testing.T) {}\n")
    return tmp_path


@pytest.mark.parametrize("key", [FAILING, FAILING + "/with_a_body", "Notes.dll › Unknown › Unknown.ServerTests.TestWrongMethodIsRefused(id: 1.5)"])
def test_the_file_is_the_one_that_writes_the_test(product, key):
    assert unit_test_quarantine.finder(product, "notes-api")(key) == (product / "notes-api/server_test.go").resolve()


def test_a_name_two_files_write_names_neither(product):
    (product / "notes-api/other_test.go").write_text(GO_TEST)

    assert unit_test_quarantine.finder(product, "notes-api")(FAILING) is None


def test_the_failing_test_is_due_its_one_fix(product):
    by_file = unit_test_one_fix._failing_by_file(product, "notes-api", {FAILING: "failed", PASSING: "passed"})

    assert by_file == {"notes-api/server_test.go": [FAILING]}


def test_in_the_run_a_file_the_report_does_not_name_is_never_moved(product):
    """Its package's other tests may call what it holds, and no run follows there to show it."""
    for state in ("one", "two"):
        unit_test_quarantine.after_a_green_measurement(product, {"notes_api › notes_api › TestStoreSaves": "failed"}, state, "notes-api")

    (entry,) = unit_test_quarantine.set_aside(product).values()
    assert entry["file"] == "notes-api/store_test.go" and entry["moved_to"] == ""
    assert (product / "notes-api/store_test.go").is_file()


def test_at_release_the_one_failing_test_is_marked_skipped_and_the_rest_still_run(product):
    """Before, no file was found and nothing was marked: the CI file stayed red and a right product was refused."""
    file = product / "notes-api/server_test.go"

    aside = unit_test_quarantine.set_aside_failing_at_release(
        product, {FAILING: "failed", PASSING: "passed"}, {FAILING: "want 405, 100%d"},
        lambda: "\tt.Skip(" in file.read_text(), "notes-api")

    assert aside == [FAILING]
    lines = file.read_text().splitlines()
    assert lines[lines.index("func TestWrongMethodIsRefused(t *testing.T) {") + 1] == '\tt.Skip("set aside at release: want 405, 100d")'


def test_a_fact_is_marked_by_its_own_attribute():
    source = "using Xunit;\npublic class ServerTests\n{\n    [Fact]\n    public async Task Refuses() {}\n\n    [Fact]\n    public void Saves() {}\n}\n"

    text, marker = unit_test_skip_marks.marked(source, "tests/ServerTests.cs", "ServerTests.Refuses", "a \"b\"")

    assert marker == '[Fact(Skip = "set aside at release: a \\"b\\"")]'
    assert text == source.replace("[Fact]", marker, 1)


@pytest.mark.parametrize(("path", "source", "name"), [
    ("server_test.go", GO_TEST, "TestWrongMethodIsRefused/with_a_body"),
    ("server_test.go", GO_TEST, "TestNotThere"),
    ("ServerTests.cs", "using Xunit;\n[Theory]\npublic void Refuses(int id) {}\n", "ServerTests.Refuses"),
])
def test_what_stands_for_several_runs_or_is_not_there_is_not_marked(path, source, name):
    assert unit_test_skip_marks.marked(source, path, name) is None
