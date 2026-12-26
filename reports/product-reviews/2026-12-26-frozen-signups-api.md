# signups-api (ARM 108), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 13:02 to 14:13
12-26 JST, one of four live runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| signups-api, run-22b328a7 | A, C, E | 10/10 | 6/6 | 9/10 | 0.917 over 12 (0.917) | 1.0 | delivered_with_known_defects | 71 min (70.5 active) |

## What worked

- Full hidden and quality marks; the locked suite ended 17 passed, 0 failed.
- Arm A fired and helped: 4 tests offered, 4 kept, and the suite's mutation read before its last lock went from 0.7 to
  1.0 over 10 conclusive changes. The final read was 0.917 over 12.
- LF.2338 fired twice (1 rewrite kept, 1 put back).

## What did not

- Capability 9/10: `test_a_workshop_with_its_places_missing_or_not_a_number_is_refused` failed. A workshop with no
  places, or places that are not a number, should be refused. The brief's hidden set did not test it.
- The release listed 13 gaps it knew it had not proven, among them a `False` made `True` at
  `workshop_sign_ups/main.py` line 53 that no test noticed.
