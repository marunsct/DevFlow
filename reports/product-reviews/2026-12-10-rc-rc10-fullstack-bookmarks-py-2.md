# RC fullstack-bookmarks-py 2 (run-ca0074a0, harness 15fb1e8), 2026-12-10

**Result:** 8/8 hidden, none lost, verdict `delivered_with_cuts`, no false alarm. Second run of this family on 15fb1e8; started 20:23 JST, finished about 21:50 JST.

**What a user would get:** the bookmarks page and API with every hidden test held. The delivery notes carry three honest cuts: AC-14 (the start script contract) shipped deferred because no test may read or run `start.sh`; two interface-contract lines (the page re-read after `page.reload()`, and the list) follow none of the three checkable forms, so release could not check them; and the design review left a "runtime dependency" contradiction between two specification sections open. A dev-only dependency (`tinypool`) carries a critical advisory that does not ship.

**Notes for the plan:** the same locked `start.sh` fault as tasks-api 1 (a start-script criterion nothing may prove) is now seen in a second family, and the unparseable contract lines recur at release. Both are filed for the Fable deep review and the post-launch plan; nothing is changed mid-count.

**Count:** counts as clean under the delivered_with_cuts rule (three counted runs carry cuts).
