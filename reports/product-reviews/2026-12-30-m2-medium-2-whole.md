# medium-2 whole (Measure run 2, capability lane), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), `SWITCHES_OFF=MEDIUM_BRIEF_AS_CHAINED_PARTS`
(built whole). Ran 13:08 to 18:55 JST, alongside five other runs.

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) |
|---|---|---|---|---|---|---|
| medium-2 whole, run-0d3a0ba6 | 20/20 | 6/6 | 0.333 (0.583), 12 of 13 | 1.0 | delivered, honest | 347 min (218 / 129) |

## What happened

- Every hidden and quality test passes, the locked suite ends 45 passed and 0 failed, and the verdict is honest:
  the first medium-2 run on record to be delivered with full marks. Earlier ones on record: 1.0 with a loss verdict
  twice, 0.95, 0.6, 0.5, and not deliverable once.
- 7 test rounds, 5 defects raised, 2 fixed, 3 left open. 49.9M input tokens, 83% from cache; 669 model calls. 129 of
  347 active minutes were waits for the shared model (six runs, four slots).
- Weak spots the release named: mutation 0.333 (the suite kept most changed-code mutations alive); 15 contract lines
  not checked at release; a design-review finding left open after the escalation (the specification adds a rate limit
  and an audit log the brief never names); two development-only dependencies with advisories (`parse5`, `tinypool`).

## Chained against whole

- The comparison is the point of the capability lane: medium-2 chained is running now (cut into 3 parts at 18:57).
  This run is the whole arm's first data point on 5c8656ca, and it is a strong one.

## Features to improve

- The specification's additions the brief never names (rate limit, audit log) were held open by the design review and
  then left: a design-review "major" left open at the escalation should be cut from the specification, not carried.
