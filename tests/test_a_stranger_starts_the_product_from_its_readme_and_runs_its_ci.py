"""At release the product is started from its README alone and its CI file's test command is run (launch plan L4).

Measured on delivered products: one service's README start line failed as written - the README never said to set
`DATA_DIR`, and the service raised at start without it - and one product's CI file ran 20 failing unit tests. Both
were "delivered": every check the release made started the product the harness's way, with `DATA_DIR` handed to it.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest

from app import completion_verdict
from app.acceptance import junit, stranger_replay, suite
from app.acceptance.criteria import number
from app.graph import delivery
from app.stacks import contract, pack_named
from app.stacks.release import ci_workflow

_BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: A service that serves every GET on `PORT`; it raises at start without `DATA_DIR` unless told otherwise.
_SERVER = """\
import http.server, os
data = os.environ["DATA_DIR"] if {needs} else os.environ.get("DATA_DIR", "data")
os.makedirs(data, exist_ok=True)
class Answer(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
http.server.HTTPServer(("127.0.0.1", int(os.environ.get("PORT", "8000"))), Answer).serve_forever()
"""

_HARNESS_README = """# Notes

## Running it

From this directory:

```sh
pip install -r requirements.txt
```

Then start it; it stays running until you stop it (Ctrl-C):

```sh
sh start.sh
```

## Testing it

```sh
.venv/bin/python -m pytest tests
```
"""


def test_the_harness_s_own_readme_names_its_start_line_alone():
    assert stranger_replay.the_start_lines(_HARNESS_README, ["sh start.sh"], ["pip install -r requirements.txt"]) == [
        "sh start.sh"]


def test_a_readme_s_start_block_is_read_with_the_variables_it_sets_and_without_its_install_line():
    readme = ("# Notes\n\n## Run\n\nStart the service:\n\n```bash\n$ npm install\n$ export DATA_DIR=./data\n"
              "$ node server.js --port 8080\n```\n\nThen ask it:\n\n```\ncurl http://localhost:8080/health\n```\n")

    lines = stranger_replay.the_start_lines(readme)

    assert lines == ["export DATA_DIR=./data", "node server.js --port 8080"]
    assert stranger_replay.on_this_port(lines, 4321) == "export DATA_DIR=./data\nnode server.js --port 4321"


def test_a_block_that_ends_installing_starts_nothing():
    readme = ("## Run\n\nSet it up and run it:\n\n```sh\npython -m venv .venv\n.venv/bin/pip install -r requirements.txt\n"
              "```\n\nThen run it:\n\n```sh\n.venv/bin/python app.py\n```\n")

    assert stranger_replay.the_start_lines(readme) == [".venv/bin/python app.py"]


def test_a_line_that_only_prepares_the_start_script_is_not_the_start():
    readme = "## Start\n\n```sh\nchmod +x start.sh\nPORT=3000 ./start.sh\n```\n"

    lines = stranger_replay.the_start_lines(readme, ["sh start.sh", "start.sh"])

    assert lines == ["PORT=3000 ./start.sh"]
    assert stranger_replay.on_this_port(lines, 5000) == "PORT=5000 ./start.sh"


def test_a_readme_with_only_requests_and_a_container_line_names_no_start():
    readme = "## Use\n\nRun it:\n\n```sh\ndocker run -p 8080:8080 notes\ncurl localhost:8080/notes\n```\n"

    assert stranger_replay.the_start_lines(readme, ["sh start.sh"]) == []


def test_the_health_route_must_answer_with_success_and_another_route_short_of_a_server_error():
    health = SimpleNamespace(kind="http", method="GET", path="/health", status=200, role="", made_through="")
    listed = SimpleNamespace(kind="http", method="GET", path="/notes", status=200, role="", made_through="")
    one = SimpleNamespace(kind="http", method="GET", path="/notes/{id}", status=200, role="", made_through="")

    assert stranger_replay.the_route_to_ask([listed, health]) == ("/health", True)
    assert stranger_replay.the_route_to_ask([one, listed]) == ("/notes", False)
    assert stranger_replay.the_route_to_ask([]) == ("/", False)
    assert stranger_replay.answered_well("`GET /health` answered 503", True) is False
    assert stranger_replay.answered_well("`GET /notes` answered 401", False) is True
    assert stranger_replay.answered_well("the service exited with code 1 before answering", False) is False


def test_the_ci_file_the_release_writes_is_replayed_by_its_unit_test_step_alone():
    pack = pack_named("python-http-api")
    commands = pack.commands("notes")

    folder, steps = stranger_replay.ci_steps(ci_workflow(pack, "notes", "Notes"))
    chosen = stranger_replay.the_test_steps(
        steps, [" ".join(commands["unit_test"])],
        [" ".join(commands["acceptance_test"]), *(" ".join(argv) for argv in commands["install"])])

    assert folder == "notes"
    assert chosen == [" ".join(commands["unit_test"])]


def test_a_ci_file_a_team_wrote_is_replayed_by_each_step_that_names_a_test():
    workflow = ("jobs:\n  build:\n    steps:\n      - uses: actions/checkout@v4\n      - run: npm ci\n"
                "      - run: npm run lint\n      - run: |\n          npm test\n")

    folder, steps = stranger_replay.ci_steps(workflow)

    assert folder == "" and steps == ["npm ci", "npm run lint", "npm test"]
    assert stranger_replay.the_test_steps(steps, []) == ["npm test"]


def _the_steps_it_runs(tmp_path, *steps):
    """What the replay runs of a CI file the product wrote, beside a locked suite in `wordstats/acceptance`."""
    contract.write(tmp_path, pack_named("python-cli"), "wordstats", "Wordstats")
    suite.save_criteria(tmp_path, number("# Brief\n## Features\n- Count the words\n"))
    spec = tmp_path / "wordstats" / "acceptance" / "test_words.py"
    spec.parent.mkdir(parents=True)
    spec.write_text("def test_counts():\n    '[AC-1]'\n")
    suite.lock(tmp_path)
    workflow = tmp_path / "wordstats" / ".github" / "workflows" / "ci.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text("jobs:\n  test:\n    steps:\n" + "".join(f"      - run: {step}\n" for step in steps))
    ran = []

    def the_sandbox(argv, category, working_directory):
        ran.append(" ".join(argv))
        return {"returncode": 0, "stdout": ""}

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=the_sandbox) == []
    return ran


def test_a_ci_step_that_runs_the_locked_suite_with_its_own_options_is_not_run_again(tmp_path):
    """Measured on a delivered part: the locked suite passed 82 of 82, its CI step ran it once more with a report
    option, one page test timed out, and the part was not deliverable."""
    assert _the_steps_it_runs(
        tmp_path, "pytest acceptance -q --confcutdir=acceptance --junitxml=out.xml", "python -m pytest ./acceptance/",
        "pytest acceptance/test_words.py") == []


def test_a_ci_step_that_runs_other_tests_is_still_run(tmp_path):
    steps = ["pytest tests acceptance -q", "pytest --ignore acceptance", "pytest checks/test_style.py"]

    assert _the_steps_it_runs(tmp_path, *steps) == steps


def _a_cli_with_its_ci_file(tmp_path):
    pack = pack_named("python-cli")
    contract.write(tmp_path, pack, "wordstats", "Wordstats")
    (tmp_path / "wordstats").mkdir()
    workflow = tmp_path / ".github" / "workflows" / "wordstats.yml"
    workflow.parent.mkdir(parents=True)
    workflow.write_text(ci_workflow(pack, "wordstats", "Wordstats"))
    return pack.commands("wordstats")["unit_test"]


def test_a_failing_ci_step_is_told_by_its_failing_tests_and_their_assertions(tmp_path, monkeypatch):
    """Measured on a delivered service: the gap quoted warnings and was cut off before any test's name, so the pass it
    held the release for could not tell which test still failed."""
    _a_cli_with_its_ci_file(tmp_path)
    monkeypatch.setenv("MEASURE_ONCE", "off")
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "off")

    def the_sandbox(argv, category, working_directory):
        report = tmp_path / "wordstats" / "test-results" / "unit.xml"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(
            '<testsuites><testsuite><testcase classname="tests.test_count" name="test_counts"/>'
            '<testcase classname="tests.test_count" name="test_refuses_a_number"><failure message="x">'
            "self = object()\nE   assert 201 == 400</failure></testcase></testsuite></testsuites>")
        return {"returncode": 1, "stdout": "DeprecationWarning: an Error is raised in a later release\n" * 40}

    (gap,) = stranger_replay.what_a_stranger_finds(tmp_path, runner=the_sandbox)

    assert "test_refuses_a_number" in gap and "201 == 400" in gap
    assert "DeprecationWarning" not in gap and "test_counts" not in gap


def test_a_ci_file_whose_unit_tests_fail_is_a_blocking_gap(tmp_path, monkeypatch):
    unit_test = _a_cli_with_its_ci_file(tmp_path)
    monkeypatch.setenv("MEASURE_ONCE", "off")
    ran = []

    def the_sandbox(argv, category, working_directory):
        ran.append((list(argv), category, working_directory))
        return {"returncode": 1, "stdout": "FAILED tests/test_count.py::test_counts - assert 3 == 2\n20 failed, 4 passed"}

    gaps = stranger_replay.what_a_stranger_finds(tmp_path, runner=the_sandbox)

    # Run once more, as the first run wrote no report.
    assert ran == [(unit_test, "test", "wordstats")] * 2
    assert len(gaps) == 1
    assert gaps[0].startswith("At release the stranger replay fails: the CI file's test command fails as written: ")
    assert "20 failed" in gaps[0]
    assert completion_verdict.is_blocking(gaps[0])


@pytest.mark.parametrize("ran", [{"returncode": 0}, {"error": "disabled"}],
                         ids=["its unit tests pass", "the sandbox cannot run the step"])
def test_a_ci_file_that_passes_or_cannot_be_run_adds_no_gap(tmp_path, monkeypatch, ran):
    _a_cli_with_its_ci_file(tmp_path)
    monkeypatch.setenv("MEASURE_ONCE", "off")

    assert stranger_replay.what_a_stranger_finds(tmp_path, runner=lambda argv, category, where: ran) == []


def _a_service(tmp_path, readme: str, needs_data_dir: bool = True, with_a_pack: bool = True):
    if with_a_pack:
        contract.write(tmp_path, pack_named("python-http-api"), "notes", "Notes")
    project = tmp_path / "notes"
    project.mkdir(exist_ok=True)
    (project / "server.py").write_text(_SERVER.format(needs=needs_data_dir))
    (project / "start.sh").write_text("#!/bin/sh\nexec python3 server.py\n")
    (project / "README.md").write_text(readme)
    return tmp_path


@pytest.fixture
def started_here(monkeypatch):
    """The product's start runs as a child of this process (in-container mode), for real."""
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")


def _no_install(argv, category, where):
    """A sandbox that runs no install: the start is replayed on what the workspace holds."""
    return {"error": "no install is run here"}


def test_a_readme_start_line_that_raises_on_an_unset_data_folder_fails_as_written(tmp_path, started_here):
    root = _a_service(tmp_path, _HARNESS_README)

    gaps = stranger_replay.what_a_stranger_finds(root, runner=_no_install)

    assert len(gaps) == 1, gaps
    assert gaps[0].startswith("At release the stranger replay fails: the README start line fails as written: ")
    assert "`sh start.sh`" in gaps[0] and "exited with code 1" in gaps[0] and "DATA_DIR" in gaps[0]
    # A README line that fails before the product answers is about the README: a known defect (LF.2203).
    assert not completion_verdict.is_blocking(gaps[0]) and completion_verdict.is_a_known_defect(gaps[0])


def test_a_readme_that_sets_the_data_folder_itself_starts_the_product(tmp_path, started_here):
    readme = "# Notes\n\nStart it:\n\n```sh\nDATA_DIR=./data PORT=8000 sh start.sh\n```\n"
    root = _a_service(tmp_path, readme)

    assert stranger_replay.what_a_stranger_finds(root, runner=_no_install) == []


def test_a_service_whose_readme_names_no_start_line_fails(tmp_path, started_here):
    root = _a_service(tmp_path, "# Notes\n\nA service for notes.\n", needs_data_dir=False)

    gaps = stranger_replay.what_a_stranger_finds(root)

    assert gaps == ["At release the stranger replay fails: the README names no line that starts the product, so a "
                    "stranger cannot start it."]


def test_the_release_names_a_failing_stranger_start_as_a_known_defect(tmp_path, monkeypatch, started_here):
    """Through the release node: a green locked suite, and a README start line that fails as written. No pack: the
    release runs no unit tests and writes no CI file, so the start is all that is replayed. Its start file stops
    without a setting of its own, which the release gives no default."""
    monkeypatch.setenv("ALLOW_COMMAND_EXECUTION", "false")
    (tmp_path / ".project-directory").write_text("notes\n")
    _a_service(tmp_path, _HARNESS_README, with_a_pack=False)
    (tmp_path / "notes" / "start.sh").write_text(
        '#!/bin/sh\n[ -n "$NOTES_KEY" ] || { echo "NOTES_KEY is not set" >&2; exit 1; }\nexec python3 server.py\n')
    suite.save_criteria(tmp_path, number("# Brief\n## Features\n- Add a note\n"))
    spec = tmp_path / "notes" / "acceptance" / "test_notes.py"
    spec.parent.mkdir(parents=True)
    spec.write_text("def test_adds():\n    '[AC-1]'\n")
    suite.lock(tmp_path)
    report = junit.Report(found=True, tests=[junit.TestResult(name="[AC-1] adds")])
    monkeypatch.setattr(suite, "run", lambda root: suite._judged(
        root, suite.AcceptanceResult(ran=True, command="pytest acceptance", report=report), True))
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)

    update = delivery.release({"repository": SimpleNamespace(root_path=str(tmp_path)),
                               "product_intake": SimpleNamespace(product_name="Notes"),
                               # Its one repair pass spent (LF.2194): what still fails is a gap.
                               "stranger_replay_held_the_release": True},
                              {"configurable": {"thread_id": "t"}}, None)
    gaps = [str(gap) for gap in update.get("completion_gaps") or []]

    replayed = [gap for gap in gaps if gap.startswith("At release the stranger replay fails: ")]
    assert replayed, json.dumps({k: str(v)[:600] for k, v in update.items()}, indent=1)
    assert "NOTES_KEY" in replayed[0]
    assert completion_verdict.verdict(gaps) == completion_verdict.DELIVERED_WITH_KNOWN_DEFECTS


@pytest.mark.parametrize("text", [stranger_replay.STRANGER_REPLAY_FAILS, stranger_replay.README_START_FAILS,
                                  stranger_replay.NO_START_LINE, stranger_replay.CI_COMMAND_FAILS,
                                  stranger_replay.FRESH_INSTALL_FAILS, stranger_replay.ON_A_FRESH_INSTALL])
def test_the_gap_text_uses_none_of_the_banned_words(text):
    assert not _BANNED.search(text)
