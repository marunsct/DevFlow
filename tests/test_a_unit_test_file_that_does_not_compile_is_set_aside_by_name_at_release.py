"""A release that ships a unit run that did not compile sets aside, by name, the unit test files the compiler names.

Measured on a service run: two of the project's three unit test files did not compile (a private field read, a value
moved out of an index); the release shipped "the project's unit tests did not compile or start" with no file named,
and the files kept every other unit test from running, for the customer's CI too. Now, when every file the compiler
names is a unit test file, each is moved aside, the unit tests run again, and the release names each file, where it
went and the compiler's first error. A file of the product named, or tests still not compiling, puts everything back.
"""
from __future__ import annotations

from types import SimpleNamespace

from app import ci, completion_verdict
from app.acceptance import junit, suite
from app.acceptance.criteria import number
from app.graph import delivery
from app.stacks import contract, pack_named

#: What `cargo check --all-targets --message-format=short` printed for the two files, from the run's own errors.
TWO_TEST_FILES = (
    "tests/storage.rs:36:32: error[E0616]: field `notes` of struct `NoteStore` is private\n"
    "tests/storage.rs:50:24: error[E0616]: field `notes` of struct `NoteStore` is private\n"
    "error: could not compile `notes_api` (test \"storage\") due to 7 previous errors\n"
    "tests/main.rs:114:14: error[E0507]: cannot move out of index of `Value`\n"
    "error: could not compile `notes_api` (test \"main\") due to 6 previous errors\n"
)
A_PRODUCT_FILE = TWO_TEST_FILES + "src/lib.rs:70:33: error[E0616]: field `notes` of struct `NoteStore` is private\n"
BROKEN = ("notes-api/tests/storage.rs", "notes-api/tests/main.rs")


def _a_rust_service(tmp_path, monkeypatch, compiler_says, *, still_broken=False):
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "on")
    monkeypatch.setenv("RELEASE_WITH_FAILING_UNIT_TESTS", "on")
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)
    (tmp_path / ".project-directory").write_text("notes-api\n")
    contract.write(tmp_path, pack_named("rust-axum-api"), "notes-api", "Notes", None, scaffolded=True)
    tests = tmp_path / "notes-api" / "tests"
    tests.mkdir(parents=True)
    for name in ("storage.rs", "main.rs", "lib.rs"):
        (tests / name).write_text(f"// {name}\n#[test]\nfn it_runs() {{}}\n")
    (tmp_path / "notes-api" / "Cargo.toml").write_text('[package]\nname = "notes_api"\nversion = "0.1.0"\n')
    suite.save_criteria(tmp_path, number("# Brief\n## Features\n- Add a note\n"))
    spec = tmp_path / "notes-api" / "acceptance" / "notes.spec.js"
    spec.parent.mkdir(parents=True)
    spec.write_text("test('[AC-1] adds', ()=>{});\n")
    suite.lock(tmp_path)
    report = junit.Report(found=True, tests=[junit.TestResult(name="[AC-1] adds")])
    monkeypatch.setattr(suite, "run", lambda root, **_: suite._judged(
        root, suite.AcceptanceResult(ran=True, command="npm test", report=report), True))

    def the_sandbox(root):
        def run(argv, category, project):
            if argv[:2] == ["cargo", "check"]:
                left = [line for line in compiler_says.splitlines()
                        if not line.startswith("tests/") or (tmp_path / "notes-api" / line.split(":")[0]).exists()]
                return {"returncode": 101, "stdout": "", "stderr": "\n".join(left)}
            return {"returncode": 0, "stdout": "", "stderr": ""}
        return run

    monkeypatch.setattr("app.stacks.scaffold.sandbox_runner", the_sandbox)

    # The unit run: it does not compile while a broken file is in the project.
    def unit_failures(root, runner=None):
        broken = still_broken or any((tmp_path / name).exists() for name in BROKEN)
        return [ci.UNIT_TESTS_DID_NOT_RUN] if broken else []

    monkeypatch.setattr(ci, "unit_failures", unit_failures)


def _release(tmp_path):
    return delivery.release({"repository": SimpleNamespace(root_path=str(tmp_path)),
                             "product_intake": SimpleNamespace(product_name="Notes"),
                             "unit_failures_accepted_at_an_escalation": [ci.UNIT_TESTS_DID_NOT_RUN]},
                            {"configurable": {"thread_id": "t"}}, None)


def test_the_files_the_compiler_names_are_set_aside_and_named_and_the_rest_stay(tmp_path, monkeypatch):
    _a_rust_service(tmp_path, monkeypatch, TWO_TEST_FILES)

    update = _release(tmp_path)

    assert update.get("stage") != "technical_lead"
    assert not (tmp_path / "notes-api/tests/main.rs").exists()
    assert not (tmp_path / "notes-api/tests/storage.rs").exists()
    assert (tmp_path / ".harness/quarantined-unit-tests/notes-api/tests/main.rs").read_text().startswith("// main.rs")
    assert (tmp_path / "notes-api/tests/lib.rs").exists(), "a file that compiles stays in the product"
    gaps = [str(g) for g in update.get("completion_gaps") or []]
    named = [g for g in gaps if "did not compile and were set aside" in g]
    assert named, gaps
    assert "notes-api/tests/main.rs" in named[0] and "notes-api/tests/storage.rs" in named[0]
    assert "cannot move out of index" in named[0] and "line 114" in named[0]
    assert not any(completion_verdict.is_blocking(g) for g in named)
    assert not any("did not compile or start" in g for g in gaps), "the unit tests ran once the files were aside"


def test_a_product_file_the_compiler_names_leaves_every_file_where_it_is(tmp_path, monkeypatch):
    _a_rust_service(tmp_path, monkeypatch, A_PRODUCT_FILE)

    update = _release(tmp_path)

    assert all((tmp_path / name).exists() for name in BROKEN)
    gaps = [str(g) for g in update.get("completion_gaps") or []]
    assert any("did not compile or start" in g for g in gaps)
    assert not any("did not compile and were set aside" in g for g in gaps)


def test_tests_that_still_do_not_compile_once_aside_are_put_back(tmp_path, monkeypatch):
    _a_rust_service(tmp_path, monkeypatch, TWO_TEST_FILES, still_broken=True)

    update = _release(tmp_path)

    assert all((tmp_path / name).exists() for name in BROKEN)
    gaps = [str(g) for g in update.get("completion_gaps") or []]
    assert any("did not compile or start" in g for g in gaps)
    assert not any("did not compile and were set aside" in g for g in gaps)


def test_off_nothing_is_set_aside(tmp_path, monkeypatch):
    _a_rust_service(tmp_path, monkeypatch, TWO_TEST_FILES)
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "off")

    _release(tmp_path)

    assert all((tmp_path / name).exists() for name in BROKEN)
