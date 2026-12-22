"""The locked suite strengthened on a stored product, on a copy: score before and after (LF.2347, plan 12-22 item 2).

Runs inside the worker (it has the toolchains, the model endpoint and the harness importable), like `mutate.py`:

    python strengthen_offline.py <workspace> <brief.md> <result.json> [--rounds 4] [--changes 10] [--held-out 10]
                                 [--most-seconds 60]

The workspace is never touched: it is copied beside itself (on the data volume, where container-mode suite runs can
mount it) twice - one copy is strengthened by `app.acceptance.strengthened_before_lock.strengthen`, with the testing
role on the deployment's default model as the suite's writer; the other keeps the suite as it was locked. Both copies
are removed at the end.

The result holds the step's own record (changes tried, conclusive, offered, kept, refused by reason, score before and
after over the changes it tried) and, with `--held-out N` (default 10), a score on changes the step never tried and so
the writer never saw: the same `N` changes measured on the suite as it was locked and as strengthened. The step's own
score is over the changes its writer was shown; the held-out score is the one to quote for over-fitting.

For ~40 stored products of the weakest families, from the host (one at a time; each copy is removed after):

    for run in $(cat runs.txt); do
      family=$(python3 -c "import json,sys; print(json.load(open('data/bench/'+sys.argv[1]+'.json'))['benchmark'])" $run)
      docker cp benchmarks/$family/brief.md $WORKER:/tmp/brief-$run.md
      docker cp scripts/bench/strengthen_offline.py $WORKER:/tmp/strengthen_offline.py
      docker compose exec -T worker python /tmp/strengthen_offline.py \\
          /app/data/workspaces/default/workspace-$run /tmp/brief-$run.md /tmp/strengthen-$run.json
      docker cp $WORKER:/tmp/strengthen-$run.json data/bench/strengthen/
    done

The model is called: run it only when the owner's model is free to take it (`loop.sh ready`).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
import uuid
from pathlib import Path


#: The writer's steps a round, and the gated writes it may have approved, at most.
RECURSION_LIMIT = 200
MOST_APPROVALS = 60


def _copy(workspace: Path, tag: str) -> Path:
    from mutate import _neither_a_file_nor_a_folder  # noqa: PLC0415 - beside this script

    copy = workspace.parent / f".strengthen-{tag}-{workspace.name}-{int(time.time())}"
    shutil.copytree(workspace, copy, symlinks=True, ignore=_neither_a_file_nor_a_folder)
    return copy


def _the_writer(copy: Path):
    """The suite's writer offline: the testing role writing the suite, on the default model, one conversation a round."""
    from langgraph.checkpoint.memory import InMemorySaver

    from app.agents.specialists import create_specialist_agent
    from app.models import build_default_chat_model

    agent = create_specialist_agent("testing", model=build_default_chat_model(), checkpointer=InMemorySaver(),
                                    repo_root=str(copy), writing_the_suite=True)

    def ask(text: str, round_: int) -> None:
        from app.agents.approval import approve_write_decision, resume_with_decision

        thread = f"strengthen-{round_}-{uuid.uuid4().hex[:8]}"
        result = agent.invoke({"messages": [{"role": "user", "content": text}]},
                              config={"configurable": {"thread_id": thread}, "recursion_limit": RECURSION_LIMIT})
        # Every gated write stops for an approval; a run's own setting approves them, and so does this, on the copy.
        for _ in range(MOST_APPROVALS):
            if not result.get("__interrupt__"):
                return
            result = resume_with_decision(agent, thread, approve_write_decision(), recursion_limit=RECURSION_LIMIT)
        raise RuntimeError(f"the writer was still asking for approvals after {MOST_APPROVALS}")

    return ask


def _contract(copy: Path) -> list[str]:
    from app.acceptance import interface_contract

    return [check.line for check in interface_contract.the_locked_contract(copy)] + interface_contract.the_unreadable_lines(copy)


def _held_out_score(copy: Path, sites: list[dict]) -> dict:
    """The locked suite's score on `sites` in `copy`: changes no test noticed, over the conclusive ones."""
    from app.acceptance import mutation, suite
    from app.stacks import contract

    found = contract.the_pack(copy)
    project = copy / str(found[1].get("project") or "") if found else copy
    held = mutation.passing(suite.run(copy, save=False))
    noticed = conclusive = 0
    for site in sites:
        original = mutation._journal_before_changing(copy, project, site)
        try:
            turned_red = held - mutation.passing(suite.run(copy, save=False))
        finally:
            mutation._restore_and_close_the_journal(copy, project / site["file"], original)
        if turned_red and turned_red == held:
            continue  # broke everything: measured nothing
        conclusive += 1
        noticed += bool(turned_red)
    return {"conclusive": conclusive, "noticed": noticed,
            "score": round(noticed / conclusive, 3) if conclusive else None}


def _untried_sites(copy: Path, tried: set[str], count: int) -> list[dict]:
    from app.acceptance import mutation
    from app.stacks import contract

    found = contract.the_pack(copy)
    if found is None:
        return []
    project = copy / str(found[1].get("project") or "")
    candidates = mutation.sites(mutation.source_files(project, set(found[0].kept_files)), project)
    left = [s for s in candidates if f"{s['file']}:{s['line']}:{s['column']}:{s['original']}>{s['replacement']}" not in tried]
    return mutation.spread(left, count)


def main(argv: list[str] | None = None) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("workspace", type=Path)
    parser.add_argument("brief", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--changes", type=int, default=10)
    parser.add_argument("--held-out", type=int, default=10)
    parser.add_argument("--most-seconds", type=float, default=60)
    args = parser.parse_args(argv)

    from app.acceptance import strengthened_before_lock as step

    brief = args.brief.read_text(encoding="utf-8")
    strengthened, as_locked = _copy(args.workspace, "s"), _copy(args.workspace, "l")
    result: dict = {"workspace": str(args.workspace)}
    try:
        try:
            record = step.strengthen(strengthened, brief=brief, contract=_contract(strengthened),
                                     ask=_the_writer(strengthened), rounds=args.rounds, changes=args.changes,
                                     most_seconds=args.most_seconds, measured_as="offline")
        except Exception as error:  # noqa: BLE001 - one product's failure is recorded, the batch goes on
            record = {"skipped": f"the step failed: {type(error).__name__}: {str(error)[:300]}"}
        result["step"] = step.summary(record)
        result["rounds"] = [{k: v for k, v in one.items() if k != "said"} for one in record.get("rounds") or []]
        tried = set(record.get("tried") or [])
        if args.held_out and record.get("conclusive"):
            sites = _untried_sites(as_locked, tried, args.held_out)
            result["held_out"] = {"before": _held_out_score(as_locked, sites),
                                  "after": _held_out_score(strengthened, sites), "changes": len(sites)}
    finally:
        shutil.rmtree(strengthened, ignore_errors=True)
        shutil.rmtree(as_locked, ignore_errors=True)
    args.out.write_text(json.dumps(result, indent=2))
    step_said = result["step"]
    print(f"{args.workspace.name}: {step_said.get('skipped') or ''} offered {step_said.get('offered', 0)}, kept "
          f"{step_said.get('kept', 0)}, refused {step_said.get('refused') or {}}; score {step_said.get('score_before')} "
          f"-> {step_said.get('score_after')}; held out {result.get('held_out')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
