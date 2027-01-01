# notes-api-php and fullstack-bookmarks (Measure run 2, arm lines 66 and 70), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Neither run was paused.

| Run | Arm | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| notes-api-php, run-67da97d1 | both on | 9/9 | 8/8 | 9/9 | 0.5 (0.5), 12 of 12 | not deliverable, honest by the rule | 205 min | 14 | 9 / 0 / 9 |
| fullstack-bookmarks, run-322d414a | both off | 8/8 | 7/7 | 7/7 | 0.417 (0.75), 12 of 14 | delivered, honest | 62 min | 3 | 1 / 1 / 0 |

## notes-api-php: full marks, held back by stale evidence (M2.18)

- The product meets every hidden test and every quality edge. The release said "not deliverable" because "the
  project's unit tests did not compile or start (their runner failed and wrote no report)". The stranger replay's CI
  test command (`vendor/bin/phpunit --log-junit test-results/unit.xml`) was reported as failing on the same output.
- That output is from a unit run two hours before the release.
  - `.harness/unit-result.json` was written at 09:25:52 JST. Its output stops after `.F...` and two
    `adapter=sqlite dataDir=.../notes-api-persistence-db3d08fd4029` lines.
  - The release-held decision (DR-16, 11:03 JST) and the final release (DR-19, 11:32 JST) quote the same text, with
    the same random directory name. The test picks a new random directory name every time it runs, so neither
    decision ran the command again.
- The product that shipped passes that command. I ran it at about 12:15 JST in the pack's own sandbox image
  (`harness-sandbox-php:pw1.64.0`, no network, 768 MB cap), on a copy of the final workspace: 75 tests, 225
  assertions, OK, exit 0, 10 MB peak. The shipped `NoteFactory` now serves the JSON-file adapter, not SQLite.
  My run differed from the harness sandbox in two ways: it ran as root, and its temporary directory was `/tmp`.
- 09:19–09:26 JST was the window when the Docker VM was drained (M2.17). The VM fell to 1320 MB at 09:25:44, eight
  seconds before the unit result was written. A PHPUnit sandbox in this run grew from 322 MB to 1.72 GB in 7 s at
  09:19. An outside kill would explain a runner that stops partway without writing a report. I did not capture which
  process was killed, so this is likely, not proven.
- The run spent 14 rounds (205 minutes) and closed none of its 9 defects. DR-17 accepted it at an escalation, so no
  code, milestone or security review ran. A dispute reclassified locked test AC-5.
- The mutation score of 0.5 is below this family's five-run mean of 0.683. Three `JsonFileStore.php` changes
  (`&&`/`||`) were not caught by any test.

## fullstack-bookmarks: clean

- Full marks in three rounds. The only defect was a page-check styling fault, fixed in round 1.
- The unit tests raise mutation from 0.417 to 0.75. Page products still sit low on mutation without them.

## Features to improve

- M2.18: a failing result is evidence only of the product it measured. Each release decision should rerun the unit
  command or the CI command, or reuse a result only when it is newer than the product's last change. A runner that
  ends without a report should be rerun once before it counts against the product: no report means "not measured",
  not "failing".
- M2.17 again: an outside kill can leave a stale failure that holds a release back long after the memory crunch.
