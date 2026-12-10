"""STATE.md's live and last-runs block is written from the records, not by hand (harness review HR2.O.2).

Hand-kept, its As-of line read 10-29 on 11-08 and its last runs were ten days old.
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path


def _module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "loop" / "state_blocks.py"
    spec = importlib.util.spec_from_file_location("loop_state_blocks", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_block_names_the_live_runs_and_the_last_scored_ones(tmp_path) -> None:
    blocks = _module()
    bench = tmp_path / "bench"
    bench.mkdir()
    for n, (family, passed) in enumerate([("web-todo", 10), ("notes-api", 8)]):
        path = bench / f"run-{n}aaaaaaa.json"
        path.write_text(json.dumps({"benchmark": family, "passed": passed, "total": 10, "false_acceptance": passed < 10,
                                    "harness": {"status": "completed"}}))
        os.utime(path, (1000 + n, 1000 + n))
    ledger = tmp_path / "ledger.csv"
    ledger.write_text("run,active_minutes,mixed_versions\nrun-1aaaaaaa,42.5,False\n")

    block = blocks.render(0, "abcdef1234", "abcdef1234", [("run-live", "running", "technical_lead")],
                          blocks.recent_scores(bench, ledger))

    assert block[0] == blocks.START and block[-1] == blocks.END
    assert "abcdef12 committed; abcdef12 deployed." in block[1]
    assert "run-live running at technical_lead" in block[2]
    assert block[3].index("notes-api 8/10") < block[3].index("web-todo 10/10"), "newest first"
    assert "FALSE ACCEPTANCE" in block[3] and "42 active min" in block[3]


def test_the_block_is_replaced_whole_and_the_rest_is_kept(tmp_path) -> None:
    blocks = _module()
    state = tmp_path / "STATE.md"
    state.write_text("# State\nintro\n**As of:** 2026-10-29 stale\n## Live now\nkept\n")
    assert blocks.rewrite(state, [blocks.START, "first", blocks.END])
    assert blocks.rewrite(state, [blocks.START, "second", blocks.END])
    text = state.read_text()
    assert "stale" not in text and "first" not in text and "second" in text
    assert text.count(blocks.START) == 1 and "## Live now\nkept" in text


def test_the_repository_s_state_has_the_block() -> None:
    text = (Path(__file__).resolve().parents[1] / "docs" / "STATE.md").read_text()
    blocks = _module()
    assert blocks.START in text and blocks.END in text


def test_deployed_is_the_running_worker_s_commit_not_the_newest_image_s(monkeypatch) -> None:
    # A deploy that did not land left a new image beside the old container; STATE named the new commit as deployed.
    import subprocess
    from types import SimpleNamespace

    blocks = _module()
    asked: list[list[str]] = []

    def run(argv, **_kw):
        asked.append(argv)
        commit = "a" * 40 if argv[:3] == ["docker", "image", "inspect"] else "b" * 40
        return SimpleNamespace(stdout=f"PATH=/bin\nHARNESS_COMMIT={commit}\n")

    monkeypatch.setattr(subprocess, "run", run)
    assert blocks._deployed() == "b" * 40
    assert asked[0][:3] == ["docker", "inspect", "langchain-worker-1"]


def _facts(**more) -> dict:
    return {"rc": {"tag": "rc-rc7", "sha": "1234567890ab", "time": "2026-12-05 12:56 JST", "fixes": "LF.900"},
            "head": "aaaaaaaa11", "deployed": "bbbbbbbb22", "latest_fix": "LF.950", "model": "some-model",
            "endpoint": "host:4001", "served": "Some-Model.gguf", "live": [("run-live-one", "running", "drafting")],
            "switches": {"built_in": 50, "optional": 90, "groups": 20, "on": 40, "past_review": ["OLD_SWITCH"]},
            "most_runs": "2",
            "suites": {"suite": {"sha": "cccccccc33", "green": False, "tree": "clean", "at": "12-10 08:46 JST"}},
            **more}


def test_the_live_table_is_written_from_the_records_and_names_what_is_stale() -> None:
    """On 12-10 the hand-kept table named a model, a deployed commit and a release candidate days old (Fable deep
    review 2026-12-10, B9): every row of it is now written from what the records say."""
    blocks = _module()

    table = "\n".join(blocks.live_table(_facts()))

    for fact in ("rc-rc7", "12345678", "some-model", "Some-Model.gguf",
                 "aaaaaaaa committed; bbbbbbbb deployed (not the same)", "LF.950", "run-live-one running at drafting",
                 "90 optional switches", "`OLD_SWITCH`", "At most 2 runs", "`suite` RED on cccccccc"):
        assert fact in table, fact


def test_a_fact_the_records_do_not_hold_is_said_to_be_unknown() -> None:
    blocks = _module()

    table = "\n".join(blocks.live_table({}))

    assert "No release candidate cut" in table and "None live" in table and "No suite marks" in table
    assert table.count("Unknown") == 3


def test_the_written_table_keeps_the_state_file_s_limits(tmp_path) -> None:
    """STATE.md holds at most 150 lines and 16,000 characters, no line over 1,000 (LR.64): a table written from long
    records must not break them."""
    blocks = _module()
    state = tmp_path / "STATE.md"
    state.write_text((Path(__file__).resolve().parents[1] / "docs" / "STATE.md").read_text())
    many = _facts(live=[(f"run-{n:08d}", "running", "x" * 200) for n in range(40)],
                  switches={"built_in": 1, "optional": 1, "groups": 1, "on": 1,
                            "past_review": [f"SWITCH_NUMBER_{n}" for n in range(200)]})

    assert blocks.rewrite(state, blocks.live_table(many))

    lines = state.read_text().splitlines()
    assert len(lines) <= 150 and len("\n".join(lines)) <= 16_000 and max(len(line) for line in lines) <= 1_000


def test_the_repository_s_state_has_the_live_table_under_live_now() -> None:
    text = (Path(__file__).resolve().parents[1] / "docs" / "STATE.md").read_text()
    blocks = _module()
    assert text.index("## Live now") < text.index(blocks.LIVE_START) < text.index(blocks.LIVE_END) < text.index(
        "## Off until measured")
