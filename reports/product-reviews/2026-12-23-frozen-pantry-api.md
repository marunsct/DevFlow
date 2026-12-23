# pantry-api (ARM 32), 2026-12-23: a scoring-rig miss

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64, then 1c95d483 from 19:23 JST (LF.2368;
`mixed_versions`). LF.2338 on. Ran at ten runs at once (19:07-22:55 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| pantry-api, run-a7225009 | A, E | 6/10, `rig_miss` | 5/6 | 5/9 | 0.636 (0.727) | 228 min |

## What happened

Every lost test fails the same way before it reaches the product: "no way to change an item with no id found". The
product changes a quantity with `PUT /items/quantity`, the item named in the body; the brief names no interface, and
the hidden rig's probe tries only `/items` (body, query, name, place/name). So the 6/10 measures the rig, not the
product; whether the change route behaves as the brief asks is unknown. First rig miss in 19 pantry-api runs. Filed
as plan §3.00 item 17 (the rig should find a change route from the product's own route list); nothing re-scored.

## What else

- The suite was locked with twelve review notes open, each naming a gap: no successful delete of an existing item
  (AC-2), refusals only through `POST /items` (AC-5), no non-whole quantity, no check of listing order. Arm A offered 3
  tests and kept 1 (2 noticed no change, 1 changed the product); its own measure went 0.5 to 0.6.
- One fix was reverted; four defects were left open. LF.2338 rewrote two unit test files and kept both.

## Added value

Probably a working service under a route shape the scorer did not expect. The run says more about the rig than the
harness, and again shows notes open at the lock (item 1).
