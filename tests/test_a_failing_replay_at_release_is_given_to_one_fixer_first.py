"""With `RELEASE_HOLD_ONE_FIXER`, a failing stranger replay is given to one fixer before the sprint is planned again.

Measured on a delivered product that passed every locked test: two holds for its README's start line and one answer
took 2 of its 3.7 active hours, and one of the plans broke the suite and was rolled back.
"""
from __future__ import annotations

import re
import subprocess
from types import SimpleNamespace

import pytest

from app.graph import hold_with_one_fixer

GAP = ("At release the stranger replay fails: the product does not start as the README says: `sh run.sh` exited with "
       "code 2; server.js was not found")


@pytest.fixture
def product(tmp_path):
    for name in ("app/README.md", "app/server.js", "app/other.js", "app/acceptance/test_app.py", "app/.ci/build.yml"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("text\n")
    for command in (["init", "-q"], ["add", "-A"]):
        subprocess.run(["git", "-C", str(tmp_path), *command], check=True)
    return tmp_path


def test_it_is_limited_to_the_product_s_files_the_failure_names(product):
    gap = GAP + "; see test_app.py and missing.js"

    assert hold_with_one_fixer.files_to_rewrite([gap], product, "app", ["app/acceptance/test_app.py"]) == [
        "app/README.md", "app/server.js"]


def _tried(broke: list[str], finds: list[str], changes: bool = True):
    steps: list[str] = []

    def rewrite(path):
        steps.append(f"rewrite {path}")
        return [path] if changes else []

    def replay():
        steps.append("replay")
        return finds

    left = hold_with_one_fixer.tried([GAP], ["app/README.md"], rewrite, replay,
                                     (lambda: "base", lambda base: broke))
    return left, steps


def test_a_fix_that_holds_is_replayed_and_leaves_nothing_to_hold_for():
    assert _tried([], []) == ([], ["rewrite app/README.md", "replay"])


def test_what_the_replay_still_finds_is_returned():
    assert _tried([], [GAP])[0] == [GAP]


@pytest.mark.parametrize("outcome", [{"broke": ["a locked test"]}, {"broke": [], "changes": False}])
def test_a_fix_put_back_or_never_made_leaves_the_hold_as_it_was(outcome):
    left, steps = _tried(finds=[], **outcome)

    assert left is None and "replay" not in steps


def test_off_in_code_nothing_is_tried(product, monkeypatch):
    monkeypatch.delenv("RELEASE_HOLD_ONE_FIXER", raising=False)

    assert hold_with_one_fixer.after_one_fixer({}, None, str(product), [GAP]) is None


def test_the_fixer_is_told_the_command_what_it_printed_and_what_is_wanted_in_no_banned_word():
    defect = hold_with_one_fixer.the_defect([GAP], "app/README.md", "backend")
    told = " ".join([defect.description, defect.reproduction_steps, defect.expected_behavior, defect.actual_behavior])

    assert "`sh run.sh` exited with code 2" in told and "runs as written from a fresh copy" in told
    assert defect.affected_files == ["app/README.md"]
    assert not re.search(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", told, re.I)


README = "# App\n\nStart it:\n\n```sh\nsh run.sh\n```\n"


@pytest.mark.parametrize(("name", "switch", "stage"), [
    ("RELEASE_HOLD_ONE_FIXER", "on", "complete"), ("RELEASE_HOLD_ONE_FIXER", "off", "technical_lead"),
    ("GREEN_PRODUCT_IN_ONE_PASS", "on", "complete")])
def test_a_release_whose_replay_the_one_fixer_repairs_goes_out_without_a_new_plan(tmp_path, monkeypatch, name, switch,
                                                                                   stage):
    """The model and the sandbox are stood in for: the model writes the README's start line, the replay reads it."""
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage

    from app.acceptance import stranger_replay
    from app.graph import delivery
    from app.tools.version_control import initialise_repository

    monkeypatch.setenv(name, switch)
    (tmp_path / ".project-directory").write_text("app")
    (tmp_path / "app").mkdir()
    readme = tmp_path / "app" / "README.md"
    readme.write_text(README)
    (tmp_path / "app" / "server.js").write_text("require('http')\n")
    initialise_repository(tmp_path)
    monkeypatch.setattr(stranger_replay, "what_a_stranger_finds",
                        lambda root, runner=None: [GAP] if "sh run.sh" in readme.read_text() else [])
    reply = "````markdown\n" + README.replace("sh run.sh", "node server.js") + "````"
    model = GenericFakeChatModel(messages=iter([AIMessage(reply)] * 9))

    update = delivery.release(
        {"repository": SimpleNamespace(root_path=str(tmp_path)), "current_sprint_index": 0, "sprint_attempts": []},
        {"configurable": {}},
        SimpleNamespace(judgement_model=None, checkpointer=None, repo_root=str(tmp_path), allow_subdirectories=True,
                        the_build_model=lambda *args, **kwargs: model))

    assert update["stage"] == stage
    assert GAP not in (update.get("completion_gaps") or [])
