# rc-rc9, tasks-api 4 and notes-api-js 3 on qwen4 (12-09)

Short end-of-run review. Neither counts toward rc-rc9: tasks-api 4 was deployed into mid-run (8e81f8a to d7b68f7), and both ended `not_deliverable` as false alarms.

## What shipped
- tasks-api 4 (run-65c719f9, 146.7 active min): hidden 10/10, edges 7/7, locked suite 50/0, mutation 0.5 (1.0 with unit tests).
- notes-api-js 3 (run-4e0423bc, 73.2 active min): hidden 9/9, edges 8/8, locked suite 14/0, mutation 0.667 (0.833 with unit tests).

## What the products lack
- Both stranger replays failed on how the README tells a stranger to start: tasks-api's line had placeholders (`PORT=<port> DATA_DIR=<dir>`) that the replay did not fill in (LF.2129); notes-api-js's start script refused to start without `DATA_DIR`, which the README's `sh start.sh` does not set (LF.2128, third run to hit it).
- notes-api-js 3 set aside 34 unit tests while the locked suite passed in full: unit-test volume far above the product's size (the review item S11, `UNIT_TESTS_BESIDE_THE_SUITE`, off).

## Does the cap switch fire?
No dispute ran in tasks-api 4 or textkit-lib 4, so `CONTESTED_TESTS_CONFIRMED`'s on-arm still shows nothing; a family that produces a judged-wrong locked test is needed (csvsum, wordstats).

## Improvements to consider
- Three of the last five small runs ended not-deliverable on the README start line alone with every hidden test passing: the start line is where the strangers' replay and the products' own words disagree most. LF.2128 and LF.2129 are the two general cases found; the next clean runs show whether any remain.
