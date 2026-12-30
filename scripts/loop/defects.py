"""Each test round's defect queue: which check raised each defect, and how it ended.

Runs INSIDE the worker container, like the other loop scripts:

    docker compose exec -T worker python - <run-id> < scripts/loop/defects.py

or `scripts/loop/loop.sh defects [run-id]`.

Reads the `defect` records the harness writes to the run's transcript
(`app.observability.defect_ledger`): one when a test round queues a defect,
and one for each thing that happens to it after - closed because an earlier
fix resolved it, fixed (with the fixer's own account), left open, reverted
because the fix broke what passed. A queue whose defects repeat one another
shows here as several lines with the same story and different sources.
"""
import collections
import glob
import json
import os
import sys

def stories_by_id(events):
    """Each defect's story across rounds, keyed by its stable id (LF.680; HR2.fix.7): the rounds it was raised
    in, its attempt outcomes in order and how it ended. Only defects raised in two or more rounds are a story;
    events without an id (runs before LF.680) are left out."""
    by_id = collections.defaultdict(list)
    for event in events:
        if event.get("defect_id"):
            by_id[event["defect_id"]].append(event)
    stories = {}
    for defect_id, its in by_id.items():
        rounds = sorted({e.get("round") for e in its if e.get("event") == "raised" and e.get("round") is not None})
        if len(rounds) < 2:
            continue
        outcomes = [e.get("event") for e in its if e.get("event") in
                    ("fixed", "left open", "unverified", "reverted", "closed", "closed without a fixer", "deferred")]
        first = next((e for e in its if e.get("event") == "raised"), its[0])
        stories[defect_id] = {"description": first.get("description") or "", "rounds": rounds,
                              "outcomes": outcomes, "ending": outcomes[-1] if outcomes else "open"}
    return stories


def joined_by_id(events):
    """Each event with no index but a defect id joins the defect last raised with that id.

    The rewrite path and the attempt-call count write the id alone; read by index, they were listed as a defect
    "raised before the ledger" in sprint "?" with another defect's description. Events are copied, not changed.
    """
    where, joined = {}, []
    for event in events:
        if event.get("event") == "raised" and event.get("defect_id") and event.get("index") is not None:
            where[event["defect_id"]] = (event.get("sprint"), event.get("index"))
        elif event.get("index") is None and event.get("defect_id") in where:
            sprint, index = where[event["defect_id"]]
            event = {**event, "sprint": sprint, "index": index}
        joined.append(event)
    return joined


def run_notes(events):
    """The ledger's notes about the run, not about one defect (a registry or web lookup): no defect id, no index.

    Read as defects, each showed as a defect "raised before the ledger" in sprint "?"; they are listed apart.
    """
    return [e for e in events if e.get("event") != "raised" and not e.get("defect_id") and e.get("index") is None]


run = sys.argv[1]
paths = sorted(glob.glob(f"{os.environ.get('TRANSCRIPTS_DIR', '/app/data/transcripts')}/{run}*.jsonl"))
if not paths:
    print("no transcript yet")
    raise SystemExit(0)

records = []
for line in open(paths[0], errors="replace"):
    try:
        records.append(json.loads(line))
    except Exception:
        continue
# Only the run as it stands: a rewind keeps the abandoned branch in the
# transcript, and its attempts were counted as the live run's - one gate run's
# re-plan showed as "attempt 3" when its record held two.
try:
    from app.observability.run_kpis import live_branch

    records = live_branch(records)
except Exception:
    pass
events = [record for record in records if record.get("kind") == "defect"]
notes = run_notes(events)
# Findings judged by their checks and work orders proved (REVIEW_FINDINGS_JUDGED_BY_THEIR_CHECKS, WORK_ORDERS_PROVED_BEFORE_THE_REVIEW): counted, not stories.
JUDGED = {"finding with a failing check", "finding made a note", "work order not performed",
          "rounds stopped: no test or check changed"}
judged = [e for e in events if e.get("event") in JUDGED
          or (e.get("event") == "closed by its check" and e.get("index") is None)]
if judged or any(e.get("event") == "closed by its check" for e in events):
    try:
        from app.observability.defect_ledger import finding_check_counts

        print(f"== findings judged by their checks: {finding_check_counts(events)}")
    except Exception:
        pass
events = joined_by_id([event for event in events if event not in notes and event not in judged])
if notes:
    print(f"== notes about the run, not one defect ({len(notes)})")
    for note in notes:
        print(f"  {note.get('at', '')[11:19]} {note.get('stage')}: {note.get('event')} - {' '.join(str(note.get('detail') or '').split())[:160]}")
if not events:
    print("no defect records in this run's transcript (it predates the ledger, or no round has run)")
    raise SystemExit(0)

# A sprint's defects are numbered within its current remediation cycle: the
# numbers only grow within a cycle and start again at 0 on a re-planned
# attempt, so a defect raised at a number no higher than one the cycle already
# holds opens a new cycle. An event about a defect raised before the ledger
# began (a run deployed onto mid-way) joins the current cycle.
cycles = collections.defaultdict(list)  # sprint -> [ {index: [events]} ]
for event in events:
    sprint, index = event.get("sprint"), event.get("index")
    sprint_cycles = cycles[sprint]
    if event.get("event") == "raised":
        held = [i for i in (sprint_cycles[-1] if sprint_cycles else {}) if isinstance(i, int)]
        if not sprint_cycles or (isinstance(index, int) and held and index <= max(held)):
            sprint_cycles.append({})
        sprint_cycles[-1][index] = [event]
    else:
        if not sprint_cycles:
            sprint_cycles.append({})
        sprint_cycles[-1].setdefault(index, []).append(event)


def _short(text, limit=110):
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


for sprint in sorted(cycles, key=lambda s: (s is None, s)):
    for attempt, defects in enumerate(cycles[sprint], 1):
        by_source = collections.Counter(
            (story[0].get("source") or "?") if story[0].get("event") == "raised" else "raised before the ledger"
            for story in defects.values()
        )
        number = "?" if sprint is None else sprint + 1
        print(f"== sprint {number}, attempt {attempt}: {len(defects)} defect(s) - "
              + ", ".join(f"{count} {source}" for source, count in by_source.most_common()))
        for index in sorted(defects, key=lambda i: (not isinstance(i, int), i if isinstance(i, int) else 0)):
            story = defects[index]
            first = story[0]
            raised = first.get("event") == "raised"
            source = (first.get("source") or "?") if raised else "raised before the ledger"
            print(f"  #{index} round {first.get('round')} [{source}] "
                  f"{first.get('owner') or '-'}: {_short(first.get('description'))}")
            for later in story[1:] if raised else story:
                print(f"      {later.get('at', '')[11:19]} {later.get('stage')}: {later.get('event')}"
                      + (f" - {_short(later.get('detail'), 160)}" if later.get("detail") else ""))
            if raised and len(story) == 1:
                print("      (nothing recorded after it was raised: still open, or the round ended first)")

stories = stories_by_id(events)
if stories:
    print(f"\n== defects raised in more than one round ({len(stories)}; by stable id)")
    for defect_id, story in sorted(stories.items(), key=lambda item: item[1]["rounds"][0]):
        print(f"  {defect_id} rounds {story['rounds']}: {' > '.join(story['outcomes']) or 'no fixer yet'}"
              f" -> {story['ending']}  | {_short(story['description'], 90)}")
