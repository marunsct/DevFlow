"""Where a run's wall-clock time goes: `loop.sh timing [run-id ...]`.

Per phase and per stage family: model time against tool time, model calls,
output tokens and the share that was reasoning, reasoning spirals, and how far
model calls overlapped. Written for the speed review of 2026-10-01 (handover
section 0.9), which found the model busy 98% of a 163-minute run and 91% of
its output reasoning. Run inside the worker, where the transcripts are.

The time with neither a model call nor a tool in flight is split by what held it (LF.1671): the innermost
`harness_step` record open at each moment (`app.observability.harness_steps`: the harness's own commands, named steps,
model calls no stage recorded); where none is, the record that ended the gap, which is all an older transcript holds.
"""
import bisect
import collections
import glob
import json
import re
import sys
from datetime import datetime


def ts(value):
    return datetime.fromisoformat(value).timestamp()


def union(intervals):
    total, end = 0.0, None
    start = None
    for a, b in sorted(intervals):
        if end is None or a > end:
            if end is not None:
                total += end - start
            start, end = a, b
        else:
            end = max(end, b)
    if end is not None:
        total += end - start
    return total


def family(stage):
    s = re.sub(r"_\d+(_\d+)?$", "", stage or "")
    if s.startswith("specialist_"):
        return "specialists"
    if s in ("test_round", "defect_fix"):
        return s
    return s


PHASE = {
    "product_manager": "1 plan", "tools_models": "1 plan", "stack_selector": "1 plan",
    "principal_architect": "1 plan", "architecture_review": "1 plan", "scrum_master": "1 plan",
    "technical_lead": "2 sprint plan", "specialists": "3 build",
    "test_round": "4 verify", "defect_fix": "4 verify", "security_review": "4 verify",
    "milestone_review": "4 verify",
}


def paused_seconds_of(records):
    """The run's recorded pauses from the run store, 0 when unreadable (HR2.Q.10). Measured: three of one day's five
    longest "stages" read from wall clock were deploy gaps of 83, 73 and 44 minutes."""
    try:
        from app.server.run_store import RunStore

        run_id = next((r.get("run_id") for r in records if r.get("run_id")), "")
        return float(RunStore().paused_seconds([run_id]).get(run_id, 0.0)) if run_id else 0.0
    except Exception:  # noqa: BLE001 - the report as it was
        return 0.0


#: The transcript kind of a step the harness took itself (`app.observability.harness_steps.KIND`).
HARNESS_STEP = "harness_step"
#: The step of a model call's own record (`harness_steps.MODEL_CALL`): idle under it is a call no stage recorded.
MODEL_CALL = "model call"


def step_label(entry):
    """`within > step`, as `harness_steps.label` names it (kept here so a worker without it still reads)."""
    within, own = str(entry.get("within") or ""), str(entry.get("step") or "")
    return " > ".join(part for part in (within, own) if part) or "harness step"


def idle_spans(recs, busy):
    """The spans of the run with no model call and no tool in flight, oldest first."""
    times = [ts(r["at"]) for r in recs if r.get("at")]
    if not times:
        return []
    spans, cursor = [], min(times)
    for a, b in sorted(busy):
        if a > cursor:
            spans.append((cursor, a))
        cursor = max(cursor, b)
    if max(times) > cursor:
        spans.append((cursor, max(times)))
    return spans


def idle_by_step(recs, busy):
    """Idle seconds by what held them (LF.1671): the innermost harness step open at each moment; where none was
    recorded, the record that ended the span ("not recorded: before ..."), which is all an older transcript can say."""
    steps = []
    for r in recs:
        if r.get("kind") == HARNESS_STEP and r.get("at") and r.get("started"):
            try:
                steps.append((ts(r["started"]), ts(r["at"]), step_label(r)))
            except (TypeError, ValueError):
                continue
    marks = sorted(
        (ts(r["at"]), r) for r in recs
        if r.get("at") and r.get("kind") != HARNESS_STEP
    )
    mark_times = [t for t, _ in marks]
    held = collections.Counter()
    for a, b in idle_spans(recs, busy):
        cuts = {a, b}
        cuts.update(t for s, e, _ in steps for t in (s, e) if a < t < b)
        cuts.update(t for t in mark_times[bisect.bisect_right(mark_times, a):bisect.bisect_left(mark_times, b)])
        edges = sorted(cuts)
        for lo, hi in zip(edges, edges[1:]):
            covering = [(s, -(e - s), name) for s, e, name in steps if s <= lo and e >= hi]
            if covering:
                name = max(covering)[2]  # the latest begun: the innermost step
            else:
                at = bisect.bisect_left(mark_times, hi)
                ended_by = marks[at][1] if at < len(marks) else {}
                what = ended_by.get("kind") or "the end"
                if ended_by.get("event"):
                    what += f" {ended_by['event']}"
                name = f"not recorded: before {family(ended_by.get('stage') or '') or '-'} {what}"
            held[name] += hi - lo
    return held, steps


def idle_report(recs, busy):
    held, steps = idle_by_step(recs, busy)
    idle = sum(held.values())
    if idle <= 0:
        return
    recorded = sum(v for k, v in held.items() if not k.startswith("not recorded"))
    print(f"idle (neither) {idle/60:.0f} min by what held it: {recorded/max(idle,1):.0%} in recorded harness steps")
    for name, seconds in held.most_common(12):
        print(f"  {name[:70]:<70} {seconds/60:6.1f} min  {seconds/idle:4.0%}")
    if steps:
        total = collections.defaultdict(lambda: [0, 0.0, 0.0])
        for s, e, name in steps:
            if name.endswith(MODEL_CALL):
                continue  # every model call has one; only the ones nothing else recorded matter, in the idle table
            row = total[name]
            row[0] += 1
            row[1] += e - s
            row[2] = max(row[2], e - s)
        print("harness steps (all time, nested steps inside their parents)   count   total_min   longest_s")
        for name, (n, seconds, longest) in sorted(total.items(), key=lambda kv: -kv[1][1])[:12]:
            print(f"  {name[:60]:<60} {n:5}  {seconds/60:9.1f}  {longest:9.0f}")


def analyse(prefix):
    paths = glob.glob(f"/app/data/transcripts/{prefix}*.jsonl")
    if not paths:
        print("no transcript for", prefix)
        return
    recs = []
    for line in open(paths[0], errors="replace"):
        try:
            recs.append(json.loads(line))
        except Exception:
            continue
    discarded = 0.0
    try:
        # The time a rewind discarded (`run_kpis.discarded_seconds`); apart from
        # the records below, so a worker deployed before it still filters those.
        from app.observability.run_kpis import discarded_seconds

        discarded = discarded_seconds(recs)
    except Exception:  # noqa: BLE001 - the wall as it spans
        pass
    try:
        # The run as it stands: what a rewind discarded is left out (`run_kpis.live_branch`).
        from app.observability.run_kpis import live_branch

        recs = live_branch(recs)
    except Exception:  # noqa: BLE001 - measured whole, as before
        pass
    times = [ts(r["at"]) for r in recs if r.get("at")]
    wall = max(max(times) - min(times) - discarded, 1.0)
    # Each stage's requests waiting for their replies, oldest first: a stage
    # asks several at once (a specification written in parts), and one open
    # request per stage paired only the last and dropped the other replies -
    # their time, calls and tokens - from every figure below.
    open_req = collections.defaultdict(list)
    model_iv, tool_iv = [], []
    calls = {}
    per = collections.defaultdict(lambda: collections.Counter())
    per_iv = collections.defaultdict(list)
    spirals = 0
    stages_seen = []
    tool_counts, tool_errors = collections.Counter(), collections.Counter()
    for r in recs:
        st, k = r.get("stage") or "", r.get("kind")
        fam = family(st)
        if k == "model_request":
            open_req[st].append(ts(r["at"]))
        elif k == "model_error" and open_req.get(st):
            open_req[st].pop(0)  # no reply: the next one is timed from its own request
        elif k == "model_response" and open_req.get(st):
            a, b = open_req[st].pop(0), ts(r["at"])
            model_iv.append((a, b))
            per_iv[fam].append((a, b))
            u = r.get("usage") or {}
            out = u.get("output_tokens") or 0
            rea = (u.get("output_token_details") or {}).get("reasoning") or 0
            if not rea and r.get("reasoning_chars"):
                # The server reported no reasoning tokens: estimate them from
                # the reasoning text's length, about four characters a token.
                rea = min(out, int(r["reasoning_chars"]) // 4)
            per[fam]["calls"] += 1
            per[fam]["out"] += out
            per[fam]["reasoning"] += rea
            per[fam]["in"] += u.get("input_tokens") or 0
            per[fam]["cached"] += (u.get("input_token_details") or {}).get("cache_read") or 0
            per[fam]["model_s"] += b - a
            if r.get("finish_reason") == "length" and not r.get("tool_calls"):
                spirals += 1
                per[fam]["spirals"] += 1
        elif k == "tool_call":
            calls[r.get("call_id")] = (ts(r["at"]), fam, r.get("tool"))
        elif k == "tool_result" and r.get("call_id") in calls:
            a, f, tool = calls.pop(r.get("call_id"))
            b = ts(r["at"])
            said = str(r.get("content") or "")[:40]
            tool_counts[tool] += 1
            if said.startswith("Error") or '"error"' in said:
                tool_errors[tool] += 1
            tool_iv.append((a, b))
            per[f]["tool_s"] += b - a
            per[f]["tools"] += 1
            if tool in ("run_terminal_command", "run_validation"):
                per[f]["cmd_s"] += b - a
        if st and (not stages_seen or stages_seen[-1] != st):
            stages_seen.append(st)
    model_busy = union(model_iv)
    tool_busy = union(tool_iv)
    any_busy = union(model_iv + tool_iv)
    tot = collections.Counter()
    for c in per.values():
        tot.update(c)
    paused = paused_seconds_of(recs)
    print(f"\n===== {prefix}  wall {wall/60:.0f} min"
          + (f" (paused {paused/60:.0f} min for deploys and rewinds, inside 'neither' below; working {max(wall - paused, 0)/60:.0f} min)"
             if paused >= 60 else ""))
    print(f"model busy {model_busy/60:.0f} min ({model_busy/wall:.0%}) | tools busy {tool_busy/60:.0f} min ({tool_busy/wall:.0%}) | neither {max(wall-any_busy,0)/60:.0f} min ({max(wall-any_busy,0)/wall:.0%})")
    print(f"model calls {tot['calls']} | output tokens {tot['out']:,} of which reasoning {tot['reasoning']:,} ({tot['reasoning']/max(tot['out'],1):.0%}) | input tokens {tot['in']:,} | spirals {spirals}")
    # The prefix the server already held: on a prefill-bound server the share
    # of input it did not have to read again (KPI U.2).
    print(f"prompt cache: {tot['cached']:,} of {tot['in']:,} input tokens served from cache ({tot['cached']/max(tot['in'],1):.0%})")
    print("tool errors: " + ", ".join(
        f"{tool} {tool_errors[tool]}/{n} ({tool_errors[tool]/n:.0%})" for tool, n in tool_counts.most_common(8)
    ))
    print(f"tool calls {tot['tools']} | summed model seconds {tot['model_s']/60:.0f} min (parallel overlap {tot['model_s']/max(model_busy,1):.1f}x)")
    if tot["model_s"]:
        print(f"throughput: {tot['out']/tot['model_s']:.0f} output tok/s per call (summed)")
    phases = collections.defaultdict(list)
    for f, iv in per_iv.items():
        phases[PHASE.get(f, "5 other")].extend(iv)
    print("phase          wall(min, model-busy)  calls   out_tok  reasoning%")
    for ph in sorted(phases):
        fams = [f for f in per if PHASE.get(f, "5 other") == ph]
        c = collections.Counter()
        for f in fams:
            c.update(per[f])
        print(f"  {ph:<14} {union(phases[ph])/60:6.0f}            {c['calls']:5}  {c['out']:8,}   {c['reasoning']/max(c['out'],1):.0%}")
    print("stage family       calls  model_min  out_tok   reas%  tools  tool_min  cmd_min  spirals")
    for f, c in sorted(per.items(), key=lambda kv: -kv[1]["model_s"]):
        print(f"  {f:<18} {c['calls']:5}  {c['model_s']/60:8.0f}  {c['out']:8,}  {c['reasoning']/max(c['out'],1):4.0%}  {c['tools']:5}  {c['tool_s']/60:7.1f}  {c['cmd_s']/60:6.1f}  {c['spirals']:3}")
    idle_report(recs, model_iv + tool_iv)
    counts = collections.Counter(family(s) for s in stages_seen)
    arch = sum(1 for s in stages_seen if s == "architecture_review")
    print(f"rework: architecture reviews {arch}, milestone reviews {sum(1 for s in stages_seen if s=='milestone_review')}, "
          f"test rounds {sum(1 for s in stages_seen if s.startswith('test_round'))}, defect-fix stages {len({s for s in stages_seen if s.startswith('defect_fix')})}, "
          f"lead plans {sum(1 for s in stages_seen if s=='technical_lead')}")


for prefix in sys.argv[1:]:
    analyse(prefix)
