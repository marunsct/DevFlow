# guestbook-app, 2026-12-21

run-064eeb1f, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (deploys into it; paused 12 h while the
GPUs were in other use). Finished 00:53 JST, about 144 active minutes. No stack pack fits this brief.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 4/4 | 7 of 8: no CI file | none |

## What worked

Every hidden and quality test passes.

## What did not

- The delivery notes say the product does not keep its contract (`npm test` exited 254). That is wrong: with no
  stack record the line ran in the workspace root, not the project folder; fixed (LF.2320).
- The custom setup was never proven: the declared acceptance command wrote no report.
- No CI file, as the harness adds none where no pack fits.
- Ten defects were left open, and the locked suite noticed 8 of 12 deliberate changes.

## Added value

A working guestbook page and JSON service with a start script and a README.
