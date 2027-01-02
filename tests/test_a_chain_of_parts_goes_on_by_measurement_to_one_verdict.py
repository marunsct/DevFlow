"""A brief built in parts reaches its last part: a part is gone on from by what its suite measured, a failed part is
built once more, and one verdict is given at the end about the whole product (R5; LF.2591-LF.2596).

Measured: 0 of 6 chains reached their last part. Six of seven stops refused to go on from a working part, four of them
with every locked test passing, and no part that failed was tried again.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest

from app.acceptance import suite
from app.acceptance.criteria import number
from app.graph import chained_parts, delivery, locked_test_judged_first, terminal_state
from app.handover.handover_document import write_for
from app.server import runs
from chains import AREAS, Chain, part_text, whole_brief

BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
REPLAY = "At release the stranger replay fails: the CI file's test command fails as written: `npm test` - one test timed out"
COULD_NOT = "could not be made to pass after fixes and re-planning"
THREE = AREAS[:3]


@pytest.fixture(autouse=True)
def a_deployment(monkeypatch, tmp_path):
    monkeypatch.setattr("app.stacks.support_matrix.the_model_and_its_tier", lambda: ("a-model", "standard"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("WORKFLOW_WORKSPACE_ROOT", str(tmp_path / "workspaces"))
    monkeypatch.setenv("WORKFLOW_UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("CHANGE_REQUEST_RUNS", "on")
    monkeypatch.setenv("MEDIUM_BRIEF_AS_CHAINED_PARTS", "on")
    monkeypatch.delenv("MAX_CONCURRENT_RUNS", raising=False)


@pytest.fixture
def dispatched(monkeypatch):
    """The runs handed to a worker: the broker is the edge, so its hand-offs are recorded here."""
    import app.server.tasks as tasks_module

    handed: list[dict] = []
    monkeypatch.setattr(tasks_module.execute_workflow_run, "delay",
                        lambda **kwargs: handed.append(kwargs) or SimpleNamespace(id=f"task-{len(handed)}"))
    return handed


@pytest.fixture
def runner(run_store, redis_container, monkeypatch):
    from app.server.events import EventBus
    from app.server.redis_client import reset_clients
    from app.server.runner import WorkflowRunner

    reset_clients()
    monkeypatch.setenv("CHECKPOINTER_TYPE", "memory")
    return WorkflowRunner(EventBus(), run_store=run_store)


def _verdict(chain: Chain) -> str:
    return runs._the_verdict(chain.run, chain.state)["verdict"]


def _released(chain: Chain, monkeypatch, **measured) -> list[str]:
    """The gaps of the real release node on the run's product, its suite's run stood in for."""
    chain.measured(**measured)
    monkeypatch.setattr(suite, "run", lambda root, **_: chain.measured(**measured))
    update = delivery.release(
        {**chain.state, "release_attempts": 99}, {"configurable": {}},
        SimpleNamespace(judgement_model=None, checkpointer=None, repo_root=str(chain.root), allow_subdirectories=True))
    assert update["stage"] == "complete"
    return update.get("completion_gaps") or []


async def test_a_chain_of_five_parts_runs_to_its_last_part_and_gives_one_verdict_on_the_whole_product(
        runner, tmp_path, dispatched, monkeypatch):
    chain = Chain(runner, tmp_path)
    assert len(chain.plan) == 5

    # Part 1, clean.
    chain.measured()
    await chain.ends()
    chain.next(dispatched)

    # Part 2, its suite green but for a criterion no interface names, and a release finding that would hold a product.
    chain.measured(failing=("keeps rule 4 of parcels",), deferred={"rule 4 of parcels": COULD_NOT})
    await chain.ends(gaps=[REPLAY])
    assert _verdict(chain) == "", "a middle part has no verdict"
    assert "No verdict is given on it" in write_for(chain.root) and "Not deliverable" not in write_for(chain.root)
    second = chain.run.run_id
    chain.next(dispatched)

    # Part 3 is told both, fails, and is built once more from part 2's product.
    assert "one test timed out" in chain.brief
    assert "keeps rule 4 of parcels" in number(chain.brief)[-1].text
    failed = chain.run
    await chain.ends("failed", error="The worker was killed for its memory.")
    chain.next(dispatched)
    assert chain.run.run_id != failed.run_id and "killed for its memory" in chain.brief
    assert chain.plan[1]["run_id"] == second and (chain.root / "deliveries/acceptance/parcels.spec.js").is_file()
    chain.measured(failing=("keeps rule 4 of parcels",), deferred={"rule 4 of parcels": COULD_NOT})
    await chain.ends()
    chain.next(dispatched)

    # Part 4, clean but for what part 2 left open.
    chain.measured(failing=("keeps rule 4 of parcels",), deferred={"rule 4 of parcels": COULD_NOT})
    await chain.ends()
    chain.next(dispatched)

    # Part 5, the last: its own release is the verdict, and it names what part 2 left out.
    gaps = _released(chain, monkeypatch, failing=("keeps rule 4 of parcels",), deferred={"rule 4 of parcels": COULD_NOT})
    assert [gap for gap in gaps if "ships deferred" in gap and COULD_NOT in gap], "said by its own criterion"
    await chain.ends(gaps=[gap for gap in gaps if "ships deferred" in gap])

    assert _verdict(chain) == "delivered_with_cuts"
    assert [chained_parts.goes_on(part["outcome"]) for part in chain.plan] == [True] * 5
    assert len(dispatched) == 5, "four later parts, one of them twice"
    assert "5 of 5 parts delivered" in write_for(chain.root)


async def test_a_chain_with_a_finding_and_a_part_built_again_ends_truthfully_at_a_part_that_fails_twice(
        runner, tmp_path, dispatched):
    chain = Chain(runner, tmp_path)

    # Part 1 goes on with a finding; part 2 fails once and then passes.
    chain.measured()
    await chain.ends(gaps=[REPLAY])
    chain.next(dispatched)
    await chain.ends("failed", error="A stage raised.")
    chain.next(dispatched)
    chain.measured()
    await chain.ends()
    second = chain.run.run_id
    chain.next(dispatched)

    # Part 3 misses its interface twice.
    first = chain.run.run_id
    for attempt in range(2):
        chain.measured(failing=("200 with the drivers",))
        await chain.ends()
        if attempt == 0:
            chain.next(dispatched)

    assert len(dispatched) == 4 and dispatched[-1]["run_id"] == chain.run.run_id, "no third attempt, no part 4"
    assert _verdict(chain) == "not_deliverable"
    assert "200 with the drivers" in " ".join(chain.run.completion_gaps)
    assert "part 3 of 5" in " ".join(terminal_state.read(chain.root)["completion_gaps"])
    page = write_for(chain.root)
    assert "2 of 5 parts delivered" in page and "Not deliverable" in page
    assert f"The last product that stands is part 2's, of run {second}" in page
    assert first in page, "the first attempt is named"
    assert page.count("not started: part 3 was not delivered") == 2
    assert not BANNED.search(page)


async def test_a_released_part_whose_suite_is_green_goes_on_past_a_finding_that_would_hold_a_product(
        runner, tmp_path, dispatched):
    chain = Chain(runner, tmp_path, THREE)
    chain.measured()

    await chain.ends(gaps=[REPLAY])
    chain.next(dispatched)

    assert chain.state["chained_parts"]["this_part"] == 1
    assert "one test timed out" in chain.brief
    assert not any("timed out" in criterion.text for criterion in number(chain.brief)), "told, never a criterion"
    assert not (chain.root / terminal_state.MARKER).exists(), "what was said of part 1 is not said of part 2"


async def test_a_part_that_breaks_an_earlier_part_s_test_is_not_built_on_though_its_release_was_clean(
        runner, tmp_path, dispatched):
    chain = Chain(runner, tmp_path, THREE)
    chain.measured()
    await chain.ends()
    chain.next(dispatched)
    chain.measured(failing=("keeps rule 2 of orders",))

    await chain.ends()
    assert "rule 2 of orders" in " ".join(chain.run.completion_gaps)
    chain.next(dispatched)

    assert chain.state["chained_parts"]["this_part"] == 1, "the same part again"


async def test_a_last_part_whose_product_lost_an_earlier_part_s_behaviour_is_not_called_delivered(
        runner, tmp_path, dispatched, monkeypatch):
    from app import completion_verdict

    chain = Chain(runner, tmp_path, THREE)
    for _ in range(2):
        chain.measured()
        await chain.ends()
        chain.next(dispatched)

    gaps = _released(chain, monkeypatch, failing=("keeps rule 2 of orders",))

    assert completion_verdict.is_blocking(next(gap for gap in gaps if "rule 2 of orders" in gap))


async def test_what_no_test_could_check_in_an_earlier_part_is_a_cut_of_the_whole_product(
        runner, tmp_path, dispatched, monkeypatch):
    from app import completion_verdict

    chain = Chain(runner, tmp_path, THREE)
    chain.measured(deferred={"rule 7 of orders": "no automated test can check the paper archive"})
    await chain.ends()
    chain.next(dispatched)
    assert "rule 7 of orders" not in chain.brief
    chain.measured()
    await chain.ends()
    chain.next(dispatched)

    [cut] = [gap for gap in _released(chain, monkeypatch) if "rule 7 of orders" in gap]

    assert completion_verdict.is_a_cut(cut) and "part 1 (Orders)" in cut and "paper archive" in cut


async def test_the_last_part_s_release_reads_the_whole_brief(runner, tmp_path, dispatched, monkeypatch):
    read: list[str] = []
    monkeypatch.setattr("app.acceptance.brief_checks.what_the_brief_checks_find",
                        lambda root, brief, **_: read.append(brief) or [])
    chain = Chain(runner, tmp_path, THREE)
    _released(chain, monkeypatch)
    await chain.ends()
    chain.next(dispatched)
    chain.measured()
    await chain.ends()
    chain.next(dispatched)
    _released(chain, monkeypatch)

    assert [area for area in THREE if f"rule 1 of {area}" in read[0]] == THREE[:1]
    assert [area for area in THREE if f"rule 1 of {area}" in read[-1]] == THREE


async def test_an_ending_written_twice_and_the_failed_run_resumed_start_nothing_more(runner, tmp_path, dispatched):
    from app.server.chained_part_runs import start_the_parts_waiting

    chain = Chain(runner, tmp_path, THREE)
    await chain.ends("failed", error="A stage raised.")
    assert len(dispatched) == 1

    await chain.ends("failed", error="A stage raised.")
    await start_the_parts_waiting(runner)
    chain.measured()
    await chain.ends()

    assert len(dispatched) == 1


async def test_a_first_part_built_again_keeps_its_own_brief_and_the_chain_s_first_run(runner, tmp_path, dispatched):
    from scripts.bench.brief_match import first_run_of

    chain = Chain(runner, tmp_path, THREE)
    await chain.ends("failed", error="A stage raised.")
    chain.next(dispatched)

    assert part_text("orders") in chain.brief and "rule 1 of parcels" not in chain.brief
    assert "from nothing" in chain.brief
    plan = (chain.root / chained_parts.PLAN_FILE).read_text()
    assert first_run_of(plan, chain.run.run_id) == "run-first"


async def test_a_part_whose_run_died_without_an_ending_is_built_again_once_it_has_stayed_failed(
        runner, tmp_path, dispatched):
    from app.server.chained_part_runs import LEFT_FAILED_SECONDS, start_the_parts_waiting

    chain = Chain(runner, tmp_path, THREE)
    chain.run.status, chain.run.error = "failed", "The worker running this stage stopped without finishing"
    runner.run_store.save(chain.run)

    await start_the_parts_waiting(runner, clock=lambda: 1000.0)
    assert dispatched == [], "recovery may resume it first"
    await start_the_parts_waiting(runner, clock=lambda: 1001.0 + LEFT_FAILED_SECONDS)

    assert len(dispatched) == 1


async def test_a_failed_part_of_a_chain_planned_before_parts_were_built_again_stays_ended(runner, tmp_path, dispatched):
    chain = Chain(runner, tmp_path, THREE)
    plan = chained_parts.read(chain.root)
    plan.pop("retries")
    chained_parts.write(chain.root, plan)

    await chain.ends("failed", error="A stage raised.")

    assert dispatched == []


async def test_a_last_part_released_with_a_finding_that_blocks_keeps_its_verdict_and_is_not_built_again(
        runner, tmp_path, dispatched):
    chain = Chain(runner, tmp_path, THREE)
    for _ in range(2):
        chain.measured()
        await chain.ends()
        chain.next(dispatched)
    chain.measured()

    await chain.ends(gaps=[REPLAY])

    assert _verdict(chain) == "not_deliverable" and len(dispatched) == 2


# --- A test that was open goes to the dispute before the product is changed for it -------------------------------------

async def test_a_test_open_when_a_part_ended_is_judged_before_the_next_part_s_product_is_changed_for_it(
        runner, tmp_path, dispatched):
    from the_fix_stage import a_defect, a_state

    chain = Chain(runner, tmp_path, THREE)
    chain.measured(failing=("keeps rule 4 of orders",), deferred={"rule 4 of orders": COULD_NOT})
    await chain.ends()
    chain.next(dispatched)
    chain.measured(failing=("keeps rule 4 of orders",))
    title = "The orders ledger keeps rule 4 of orders"
    [own] = [c.id for c in number(chain.brief) if c.text == title]
    state = a_state(chain.root, a_defect(f"[{own}] rule 4 is not kept", fix_attempts=0), **chain.state)

    sent = locked_test_judged_first.before_the_fixer(state, state["remediation"], 0)

    assert sent is not None and sent["stage"] == "acceptance_dispute"
    assert title in sent["dispute_reason"] and not BANNED.search(sent["dispute_reason"])


async def test_a_test_ruled_wrong_holds_no_part_and_the_next_is_told_it_is_not_binding(runner, tmp_path, dispatched):
    chain = Chain(runner, tmp_path, THREE)
    line = "200 with the orders"
    chain.measured(failing=(line,), deferred={line: "its locked test cannot pass whatever is built: it asks for a token"})
    title = next(name for _, name in suite.declared_tests(chain.root) if name.endswith(line))
    suite.record_judged_unpassable(chain.root, {title.split("]")[0].strip("["): [title]})

    await chain.ends()
    chain.next(dispatched)

    assert chain.state["chained_parts"]["this_part"] == 1
    assert f"not binding: `{title}`" in chain.brief
    assert locked_test_judged_first.contested_at_the_lock(chain.root, title) == ""


# --- How many parts a brief may have ----------------------------------------------------------------------------------

@pytest.mark.parametrize("criteria, most", [(0, 3), (22, 3), (32, 3), (45, 4), (64, 5), (130, 8)])
def test_the_parts_a_brief_may_have_follow_its_size(criteria, most):
    assert chained_parts.most_parts({"measures": {"criteria": criteria}}) == most


def test_the_model_is_told_how_many_parts_the_brief_may_have():
    asked = chained_parts.request_for(whole_brief())

    assert "into two to 5 smaller briefs" in asked and not BANNED.search(asked)


def test_a_later_part_is_told_every_interface_before_it():
    parts = [chained_parts.Part(area, part_text(area), f"GET /{area}") for area in AREAS]

    told = chained_parts.brief_of(parts, 3)

    assert all(f"GET /{area}" in told for area in AREAS[:3]) and not BANNED.search(told)


def test_what_a_part_is_told_of_the_parts_before_it_avoids_the_banned_words():
    from app.graph import part_briefs

    told = part_briefs.composed("# A\n", again=part_briefs.again_said("it failed", first=False), found=[REPLAY],
                                left_open=[{"text": "Keeps a rule", "tests": ["a"], "ruled_wrong": ["b"]}])

    assert "second time" in told and "judged against the brief" in told and "Put right" in told
    assert not BANNED.search(told)


def test_an_open_criterion_never_becomes_the_only_criteria_of_a_part_written_in_prose():
    from app.graph import part_briefs

    told = part_briefs.composed("# A\n\nA service that keeps orders.\n",
                                left_open=[{"text": "Keeps rule 1"}, {"text": "Keeps rule 2"}])

    assert "Keeps rule 1" in told and number(told) == []
