# CAP medium-1 whole, 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on,
`MEDIUM_BRIEF_AS_CHAINED_PARTS` off (built whole). Ran at ten runs at once (21:00 12-24 to 01:36 12-25 JST).

| Run | Hidden | Quality | Handoff | Wall |
|---|---|---|---|---|
| CAP medium-1 whole, run-9f909880 | 0/17 | 0/6 | 0.875 | 276 min, **failed** |

## What failed

- **The worker process running it was killed for memory** (plan item 26, the week's second kill) while the run was in
  `drafting`, 4.6 hours in. The run was left failed, not resumed, as the handover says for a memory kill; its stale
  in-flight marker was removed (item 28).
- The product was caught mid-change: its server fails in its startup hook, so every hidden test failed at setup.
  The 0/17 measures the kill, not the build: the week's medium-1 chained-off run scored 17/17.

## Before the kill

- It spent about two hours in `principal_architect` (21:00 to about 23:10), then built through its acceptance suite,
  backend (`specialist_backend_7`) and UI (`specialist_ui_ux_8`) work orders.

## Next

CAP medium-2 whole, started when memory allows.
