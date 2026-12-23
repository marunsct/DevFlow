# tasks-api-change (ARM 55), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout (LF.2370). LF.2338 on. Ran at ten
runs at once (02:36-05:55 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Wall |
|---|---|---|---|---|---|---|---|
| tasks-api-change, run-9d2d2835 | C, D (neither fired) | 15/15 | 7/7 | 7/7 | 0.917 (0.917) | 0.875 | 199 min |

## What worked

- Full hidden, quality and capability marks on a change made to an existing product. The suite is strong: 0.917.

## What did not

- A major milestone-review finding was recorded as minor and left open: `POST /signup` accepts a whitespace-only
  username. No hidden test probes it.
- One locked test, on the filter being scoped to the signed-in person, was moved under dispute.
- At release, the harness gave `start.sh` the packs' default `DATA_DIR` lines, and handoff scored 0.875.

## Added value

A clean change run. The severity filter hid a real input-validation gap; it adds to the severity-filter note from
earlier runs.
