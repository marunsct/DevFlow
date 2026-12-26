# roombook-api (ARM 178), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 13:54 12-26
JST; paused by the RAM guard 14:58 (host near 10 GB from another project's tests), resumed 15:03, finished 16:19.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| roombook-api, run-f390c6c6 | C, E | 10/10 | 5/5 | 6/6 | 0.333 over 12 (0.75) | 1.0 | delivered_with_known_defects | 139.3 min |

## What worked

- Full marks on every hidden set through a pause and a resume; the locked suite ended 22 passed, 0 failed.
- LF.2338 fired three times (2 rewrites kept, 1 put back).

## What did not

- The locked suite's own mutation read was 0.333 over 12 conclusive changes (0.75 with the unit tests). It missed,
  among others, `True` made `False` at `meeting_room_bookings_service/server.py` line 524 and `==` made `!=` at
  `meeting_room_bookings_service/main.py` line 65. Arm A was off.
- The release listed 26 gaps it knew it had not proven.
- 139 active minutes for a small brief. The release check sent it back to defect fixing once, about 16:05, and the brief has
  no acceptance criteria written out (plan 3.00 item 39).
