# roombook-api, 2026-12-21

run-f657e9cc, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 14:45 JST, about 100 active minutes (started after the
host's stop, so no gap in it).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 5/5 | all present | none |

## What worked

Every hidden and quality test passes and all 25 locked tests pass.

## What did not

- Verdict "delivered with cuts": three unit tests were set aside (they failed twice while the locked acceptance suite passed
  in full), and 19 interface-contract lines were not checked at release, among them writes never sent an unparsable body or
  16 creates at once.
- The locked suite noticed 8 of 12 conclusive deliberate changes (0.67; 0.83 with the unit tests); one missed was `True`
  made `False` at `router.py` line 255.
- The product serves through Python's `http.server`, flagged as a development server.
- Locked tests ask less than the criteria: the restart test does not start the service through `start.sh`, and the
  touching-bookings overlap case is not covered.

## Added value

A working room-booking service with a start script, persistence and a README.
