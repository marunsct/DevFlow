# guestbook-app, 2026-12-19

run-d911865c, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions** (started 19:49 JST; later
deploys). Completed about 22:33 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 4/4 | delivered | 1.0 | none |

The locked suite caught 8 of 12 deliberate changes; the unit tests added none.

## What did not

- **The stack had no pack** (a plain Node server set up by hand), so no probe ran against its contract: unparsable
  bodies, simultaneous creates and 17 contract lines went unchecked. The delivery says so.
- The suite was locked with six review points still open, among them a "nothing was saved" check that only looks
  for its own marker.
- Two wrong locked tests were disputed and reclassified.

## Added value

A working guestbook page and service that meets the brief.
