# Shakedown, 2026-12-23: shortlinks-api, csvsum-cli, web-todo, tasks-api-change (sealed)

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Sealed (U2), with arms A, C, D, E and LF.2338 on. Mixed versions (the
04:48 and 06:03 deploys).

| Run | Wall (JST) | Hidden | Quality | Capability | Mutation | Verdict |
|---|---|---|---|---|---|---|
| shortlinks-api, run-4f01efb3 | 04:19-06:40 | 8/8 | 4/4 | 7/7 | 0.4 (thin: 5 conclusive) | delivered with cuts |
| csvsum-cli, run-b1c44ea3 | 04:49-06:45 | 9/9 | 6/6 | 6/6 | - | delivered |
| web-todo, run-acabcea6 | 04:51-06:47 | 10/10 | 6/6 | 6/6 | 0.75 (0.92 with unit tests) | delivered |
| tasks-api-change, run-ef14932b | 04:19-06:53 | 15/15 | 7/7 | 7/7 | 0.92 | **failed** (not ready to release) |

## What worked

- Every product passes every hidden, quality and capability test, including the first change-request product, which
  kept all 15 of the earlier product's and the change's hidden tests.
- Arm A acted on web-todo (0.8 to 0.9, 1 of 2 offered tests kept, 6 minutes) and on shortlinks-api, and checked
  csvsum-cli's suite without adding to it.

## What did not

- **A correct change-request product was refused at release by a sealed-mode bug (LF.2367).** The run started from
  an earlier product, so it had no pack record. Its acceptance suite passed 40 of 40. The harness's own start of the
  product, `sh start.sh`, then ran in a container chosen by the executable alone, a bare Debian: `python3: not found`.
  In-container mode had run it in the worker, which has Python. Fixed: with no pack record the image is that of the
  language the workspace's own source is written in.
- tasks-api-change also escalated twice on "every existing behaviour unchanged" and on `start.sh` staying at the root,
  before the release refusal.
- shortlinks-api: two unit tests set aside beside a green suite; the mutation sample was too thin to compare.

## Added value

Four correct products. The change-request rig did its job on its first run, exposing a sealed-mode gap no greenfield
run could: every greenfield run has a pack record.
