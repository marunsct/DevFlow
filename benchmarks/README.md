# Benchmarks

Briefs across the kinds of product the harness builds, each with **hidden
acceptance tests** written by a person from the brief and never shown to the
harness. A benchmark run's score is the share of hidden tests its product
passes; that, not a judgement after reading the code, is how the harness is
measured. See `docs/architecture-decisions.md ADR-0005`.

| Benchmark | Kind | Language | Hidden tests | Runner |
|---|---|---|---|---|
| `web-todo` | browser app | JavaScript | 10 | Playwright |
| `notes-api` | HTTP service | Python | 9 | pytest + httpx |
| `wordstats-cli` | command-line program | Python | 8 | pytest (as a process) |
| `textkit-lib` | library | Python | 8 | pytest (by import) |
| `fullstack-bookmarks` | page + its own service | JavaScript | 8 | Playwright (page and API) |
| `web-todo-react` | browser app | TypeScript, React | 10 (`web-todo`'s) | Playwright |
| `notes-api-js` | HTTP service | JavaScript | 9 (`notes-api`'s) | pytest + httpx |
| `notes-api-hono` | HTTP service | TypeScript, Hono (no pack) | 9 (`notes-api`'s) | pytest + httpx |
| `notes-api-go` | HTTP service | Go, net/http (LR.43 pack sweep) | 9 (`notes-api`'s) | pytest + httpx |
| `notes-api-rust` | HTTP service | Rust, axum (LR.43 pack sweep) | 9 (`notes-api`'s) | pytest + httpx |
| `notes-api-java` | HTTP service | Java, Spring Boot (LR.43 pack sweep) | 9 (`notes-api`'s) | pytest + httpx |
| `notes-api-csharp` | HTTP service | C#, ASP.NET Core (LR.43 pack sweep) | 9 (`notes-api`'s) | pytest + httpx |
| `notes-api-php` | HTTP service | PHP, Slim (LR.43 pack sweep) | 9 (`notes-api`'s) | pytest + httpx |
| `notes-api-ruby` | HTTP service | Ruby, Sinatra (LR.43 pack sweep) | 9 (`notes-api`'s) | pytest + httpx |
| `shortlinks-api` | HTTP service | Python (held out since 2026-11-17, LR.41: not tuned on) | 8 + 4 quality | pytest + httpx |
| `notes-api-falcon` | HTTP service | Python, Falcon (no pack) | 9 (`notes-api`'s) | pytest + httpx |
| `fullstack-bookmarks-py` | page + its own service | Python service, HTML/JS page | 8 (`fullstack-bookmarks`'s) | Playwright (page and API) |
| `tasks-api` | HTTP service with accounts and per-user data | Python | 10 | pytest + httpx |
| `tasks-api-change` | brownfield: a change to `tasks-api`'s product | Python | 15 (10 old, 5 new) | pytest + httpx |
| `notes-api-stale-knowledge` | HTTP service | Java, Spring Boot 4.2 (stale-knowledge trap; held out since 2026-11-25) | 9 (`notes-api`'s) + 8 + 1 quality | pytest + httpx |
| `expenses-api` | HTTP service, CRUD and totals per category | Python (customer brief, held out since 2026-12-02) | 10 + 6 quality | pytest + httpx |
| `csvsum-cli` | command-line program, file in, text or JSON out | Python (customer brief, held out since 2026-12-02) | 9 + 6 quality | pytest (as a process) |
| `fullstack-reading-list` | page + its own service | JavaScript, Node (customer brief, held out since 2026-12-02) | 10 + 5 quality | Playwright (page only) |
| `pantry-api` | HTTP service, a closed set of places, filters and a summary per place | Python (customer brief, held out since 2026-12-11) | 10 + 6 quality | pytest + httpx |
| `hours-cli` | command-line program, a custom line format in, text or JSON out | JavaScript, Node (customer brief, held out since 2026-12-11) | 9 + 6 quality | pytest (as a `node` process) |
| `signups-api` | HTTP service, places with a waiting list passed on in order | Python (customer brief, held out since 2026-12-13) | 10 + 6 quality | pytest + httpx |
| `dupes-cli` | command-line program, a folder tree in, copies grouped by content | Python (customer brief, held out since 2026-12-13) | 10 + 5 quality | pytest (as a process) |
| `openhours-lib` | library, a written week and holidays in, open now / next opening / next closing out | Python (customer brief, held out since 2026-12-13) | 10 + 5 quality | pytest (by import) |
| `countdown-page` | browser app, days until each date counted on the day it is opened | any (customer brief, held out since 2026-12-13) | 10 + 5 quality | Playwright |
| `polls-api` | HTTP service, polls with one vote a person and results in shares | Python (first contact, held out since 2026-12-17) | 9 + 6 quality | pytest + httpx |
| `league-api` | HTTP service, match results in, a league table ordered by four rules out | JavaScript, Node (first contact, held out since 2026-12-17) | 9 + 6 quality | pytest + httpx |
| `roombook-api` | HTTP service, room bookings that may not overlap | Python (first contact, held out since 2026-12-17) | 10 + 5 quality | pytest + httpx |
| `accesslog-cli` | command-line program, a web server log in, counts and top paths out | Python (first contact, held out since 2026-12-17) | 9 + 4 quality | pytest (as a process) |
| `splitbill-cli` | command-line program, shared payments in, each person's balance out | JavaScript, Node (first contact, held out since 2026-12-17) | 10 + 4 quality | pytest (as a `node` process) |
| `recipescale-cli` | command-line program, a recipe scaled to a number of people | Python (first contact, held out since 2026-12-17) | 9 + 4 quality | pytest (as a process) |
| `isbn-lib` | library, ISBN-10/13 checked and converted | Python (first contact, held out since 2026-12-17) | 9 + 6 quality | pytest (by import) |
| `numerals-lib` | library, Roman numerals both ways in the standard form only | Python (first contact, held out since 2026-12-17) | 8 + 6 quality | pytest (by import) |
| `tipsplit-page` | browser app, a bill's tip and each person's share as typed | JavaScript, static page (first contact, held out since 2026-12-17) | 9 + 5 quality | Playwright |
| `guestbook-app` | page + its own service, a guestbook with a JSON API | JavaScript, Node (first contact, held out since 2026-12-17) | 9 + 4 quality | Playwright (page and API) |
| `notes-api-change` | brownfield: a change to `notes-api`'s product (tags, a tag filter, search); capability lane | Python | 14 (9 old, 5 new) + 8 quality | pytest + httpx |
| `wordstats-cli-change` | brownfield: a change to `wordstats-cli`'s product (`--unique`, `--min-length`); capability lane | Python | 13 (8 old, 5 new) + 6 quality | pytest (as a process) |
| `textkit-lib-change` | brownfield: a change to `textkit-lib`'s product (a slug separator, initials, reading time); capability lane | Python | 13 (8 old, 5 new) + 7 quality | pytest (by import) |
| `web-todo-change` | brownfield: a change to `web-todo`'s page (clear completed, a count left, description edits); capability lane | JavaScript | 16 (10 old, 6 new) + 6 quality | Playwright |
| `accesslog-cli-change` | brownfield: a change to `accesslog-cli`'s product (methods, bytes per path, a status filter); capability lane | Python (held out since 2026-12-22) | 14 (9 old, 5 new) + 4 quality | pytest (as a process) |
| `roombook-api-change` | brownfield: a change to `roombook-api`'s product (room capacity, people per booking, moving a booking); capability lane | Python (held out since 2026-12-22) | 16 (10 old, 6 new) + 5 quality | pytest + httpx |
| `league-api-change` | brownfield: a change to `league-api`'s product (remove a match, a team filter, recent form); capability lane | JavaScript, Node (held out since 2026-12-22) | 14 (9 old, 5 new) + 6 quality | pytest + httpx |
| `splitbill-cli-change` | brownfield: a change to `splitbill-cli`'s product (uneven shares, `--settle`, the total); capability lane | JavaScript, Node (held out since 2026-12-22) | 15 (10 old, 5 new) + 4 quality | pytest (as a `node` process) |
| `numerals-lib-change` | brownfield: a change to `numerals-lib`'s product (small letters, `is_roman`, `add_roman`); capability lane | Python (held out since 2026-12-22) | 13 (8 old, 5 new) + 6 quality | pytest (by import) |
| `medium-1` | page + its own service, a team task dashboard: accounts with refresh and logout, sharing, filters, reminders, statistics; capability lane | any (medium brief from `tests/brief_medium.md` with an Interface added) | 17 + 6 quality | pytest + httpx |
| `medium-2` | page + its own service, a shop's stock and orders: two roles, restocks, all-or-nothing orders, a sales summary; capability lane | any (medium brief) | 20 + 6 quality | pytest + httpx |

The last two hold the `browser-react` and `node-http-api` stack packs to the
same hidden tests as their siblings: the briefs differ only in the stack they
ask for, and the tests reach the product only through the brief's interface.
They are coverage, not part of the gate below. `tasks-api` is the class the medium brief failed on live: sign-up, sign-in with a token, items per person, persistence, and a service started from `PORT` and `DATA_DIR` alone (its standard-library reference scores 10 of 10). `fullstack-bookmarks-py` does the same for a Python service behind the page (its standard-library reference scores 8 of 8). `notes-api-hono` asks for a stack no pack covers, so its run goes through
the setup stage (`app.stacks.custom_setup`): the agents set the project up and
the harness proves it; its reference (Hono on Node, TypeScript run directly)
scores 9 of 9.

`tasks-api-change` is the brownfield family (plan BW.3): its run starts from the tasks-api
reference (`base/`, uploaded into the workspace by `loop.sh bench`) with a brief for due dates,
a done filter and a summary. The hidden suite is tasks-api's ten tests and five for the change,
so a run that adds the features and breaks what was there loses points. The base scores 10 of 15
(every old test, no new one) and the reference 15 of 15.

## The stale-knowledge trap (`notes-api-stale-knowledge`)

Every family above already scores full hidden marks, so outside knowledge (the stack facts, the stuck lookup, the API
cards of HK.7) can move no hidden score on them (`reports/research/2026-11-24-agents-that-work-like-a-team.md`,
section (e)3). This family asks for a framework whose current major line is newer than a model's training data and
renamed or removed what the line before had; the hidden tests are `notes-api`'s nine, unchanged. Which framework is
data: `bench.json`'s `asked_release` (framework, ecosystem, package, major, latest release and dates, the day it was
checked), and the brief's Technical Constraints ask for that line in a person's words. Refresh both when the model
changes or the line ages into training data. The quality set is `notes-api`'s plus one test,
`quality/test_built_on_the_release_asked_for.py`: every version the product's manifests declare for the package is on
the asked major (a product that passes the nine tests on the older line it knows did not do what the brief says). The
scorer gives a quality set the benchmark's folder as `BENCH_DIR` for this. It is **held out** (`held_out_since`):
Measure runs only (`MEASURE=1 loop.sh bench notes-api-stale-knowledge`), since a fix written after its hidden failures
would tune the harness to one framework's changes.

Today's line, checked 2026-11-25:

- **Spring Boot 4.** 4.0.0 released 2025-11-20 (<https://github.com/spring-projects/spring-boot/releases/tag/v4.0.0>);
  the newest is 4.2.0, released 2026-11-19 (<https://github.com/spring-projects/spring-boot/releases/tag/v4.2.0>;
  Maven Central's `org/springframework/boot/spring-boot/maven-metadata.xml` gives `release` 4.2.0, after 4.0.0-4.0.10
  and 4.1.0-4.1.3).
- What the 4.0 line renamed or removed, from the Spring Boot 4.0 Migration Guide
  (<https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide>, read 2026-11-25):
  Jackson 3 is the JSON library, "with `com.fasterxml.jackson` becoming `tools.jackson`" (the 4.2.0 starter's
  `spring-boot-jackson` depends on `tools.jackson.core:jackson-databind` 3.1.8, not the 2.x artifact, so
  `import com.fasterxml.jackson.databind.ObjectMapper` no longer compiles without an added dependency), and an
  auto-configured `JsonMapper` replaces the `ObjectMapper` bean; `@MockBean` and `@SpyBean` were removed for
  `@MockitoBean` and `@MockitoSpyBean`; `@SpringBootTest` no longer gives MockMvc, `TestRestTemplate` or `WebClient`
  without `@AutoConfigureMockMvc` / `@AutoConfigureTestRestTemplate`, and `TestRestTemplate` moved to
  `org.springframework.boot.resttestclient`; `spring-boot-starter-web` is deprecated for `spring-boot-starter-webmvc`,
  each technology with its own `-test` starter (`@WebMvcTest` is now
  `org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest`, read from the 4.2.0 `spring-boot-webmvc-test` jar);
  Java 17 or later, Jakarta EE 11 and Servlet 6.1.

The harness's Java pack pins Spring Boot 3.4.5 (`stacks/packs/java_spring_api.py`); since LF.1311 a brief's stated line
wins at the scaffold (`stacks/stated_releases.py`): this brief is scaffolded on the newest 4.2 release the toolchain
runs, with the pack's Spring Boot 4 starters, smoke test and golden store, and falls back to 3.4.5, said in the stack
facts, only when that setup fails its own smoke test.

## Customer briefs, held out (`expenses-api`, `csvsum-cli`, `fullstack-reading-list`)

Every brief above states its interface line by line; a customer's will not (launch plan L2). These three are written
the way a customer writes: 100-250 words of prose, no Interface section, no route list, no numbered criteria, a few
choices left open. Their `bench.json` says `customer_brief`. Their tests rely on nothing the brief does not say: where
it leaves a name open (a route, a JSON key, a label), the tests find it the most tolerant way, trying the usual
spellings and the product's own documents and failing only when none is there; any 2xx is a success and any 4xx a
refusal. Each folder's `NOTES.md` says what the brief probes and how its tests find the product. They are **held out**
(`held_out_since`): Measure runs only (`MEASURE=1 loop.sh bench <name>`), never a source of fixes until the release
candidate is counted. Each has a `reference/` scored to full marks (hidden and quality) and a `mutants.json`: wrong
references, each one plausible bug as exact edits to the reference with the tests that must catch it. A tolerant test
could pass a wrong product; the mutants prove these do not. `python scripts/bench/mutants.py <benchmark dir> <out dir>`
builds them, to be scored like any product; `tests/test_the_customer_briefs_tests_pass_a_right_product_and_fail_wrong_ones.py`
runs the Python families' references and mutants (the browser family's needs Playwright, so it is scored by hand).
A benchmark whose reference is still to be written says so with `reference_pending` in its `bench.json`.

`pantry-api` and `hours-cli` (2026-12-11) are two fresh customer briefs for the release go/no-go, in domains no family
above shares: a Python service for food kept in three places (a merge rule, two filtered views, a summary per place),
and a Node.js command totalling hours per client from a plain text log (`--client`, `--month`, `--json`, a wrong line
named by its number). `hours-cli` is the first held-out program outside Python; its tests run what `npm link` would
install (`package.json`'s `bin`) with `node`. Their tests were proven on throwaway references kept out of the
repository (each `NOTES.md`): a right one and one taking the open choices the other way score full marks, an empty
product none, and every wrong one loses the tests aimed at it. Their `reference/` and `mutants.json` are still owed
(`reference_pending`), so they are not in the reference-and-mutants test yet.

`signups-api`, `dupes-cli`, `openhours-lib` and `countdown-page` (2026-12-13) are four more fresh customer briefs for a
future frozen batch, one of each kind, unlike every family above in domain and shape: a service whose core is a rule
over time (places, a waiting list kept in order, a place given up passed on at once), a program that reads a folder
tree rather than a file (copies by content, never deleting), a library of date and time questions on a hand-written
week, and a server-less page whose numbers depend on the day it is opened. Their rigs name nothing the brief leaves
open: each reads the product's own declaration first (an OpenAPI document; `pyproject.toml`, `setup.cfg` or `setup.py`
scripts) and then tries every usual spelling (routes, field names, how the program starts, export names, labels),
failing with "rig could not find ..." rather than scoring a right product wrong.
`tests/test_the_second_held_out_briefs_read_any_usual_shape.py` runs each rig, as the scorer runs it, on two right
products spelled differently (full marks), one with a plausible bug (it loses exactly the tests aimed at it) and an
empty one (every test says what the rig could not find); the page family's part needs a Playwright runner and is
skipped without one. `reference/` and `mutants.json` are still owed (`reference_pending`).

## The first-contact pool (2026-12-17)

`polls-api`, `league-api`, `roombook-api`, `accesslog-cli`, `splitbill-cli`, `recipescale-cli`, `isbn-lib`,
`numerals-lib`, `tipsplit-page` and `guestbook-app` are ten briefs no harness version has run, written for the
qualification batch's first-contact criterion (Q6) of the launch-readiness review
(`reports/reviews/2026-12-16-fable-launch-readiness-review.md`, C5): three services, three programs, two libraries, a
page and a page with its own service, in Python or JavaScript, each in a domain no family above shares. Their
`bench.json` says `first_contact` and `held_out_since`: Measure runs only (`MEASURE=1 loop.sh bench <name>`), each run
once in a batch, on no sweep or release-candidate plan (`scripts/loop/rc.py` leaves `first_contact` families out), and
never cited by a fix while it is in the pool. Unlike the customer briefs they are written in a person's words but spell
out what the tests read (the command, routes, fields, labels, status codes and errors), so a competent engineer reading
only the brief passes the hidden tests; every quality test holds a rule the brief states in a sentence.

Each rig was checked in both directions before use (`scripts/bench/rig_check.py <name> --check`, which scores with
`score.py`'s own `score()`): a reference product under `.rig-check/<name>/reference/` passes every hidden and quality
test, a deliberately broken one under `.rig-check/<name>/broken/` fails exactly the tests its `expect.json` names (at
least one hidden and one quality), and an empty product fails every test. The results are in
`reports/audits/2026-12-17-first-contact-pool-rig-check.md`. After its first batch is scored a brief leaves the pool
(remove `first_contact`) and becomes an ordinary held-out family.

## The capability set and the capability lane (combined plan 2026-12-22, item 6)

30 of 39 families sat at full hidden marks for weeks: the benchmark could show a regression and never an improvement.
Three additions give it room to rise; the hidden set and its score are unchanged, so every score stays comparable with
history.

- **A capability set per family** (`capability/`, `bench.json` `"capability": {"runner", "tests"}`): 5-10 more held-out
  tests, each on one rule the brief states in one sentence that neither the hidden nor the quality set checks
  (every member of a set the brief lists, exact values against an oracle written in the test, the "nothing stored" half
  of a refusal, persistence of changes and deletes, per-user isolation, boundaries the brief names). `score.py` runs
  it beside the others and records `capability_passed` / `capability_total` / `capability_score` and each test in
  `data/bench/<run>.json`; it is not part of the hidden score, the false-acceptance flag or the verdict's honesty.
  Each test quotes its sentence (`Brief: "..."` in its docstring, or in the `//` comment above a Playwright `test(`),
  and is proven both ways by `scripts/bench/check_added_tests.py <name>` (or `--all`; `--static` for the quotes and
  counts alone): it passes on the family's reference (`reference/`, `.rig-check/<name>/reference/`, or the reference of
  the family it copies) and fails on a copy of that reference with the rule broken (`capability-breaks.json`, the
  format of `mutants.json`, every test named by at least one break). A sibling whose hidden tests are another family's
  holds that family's set byte for byte (`tests_from`, or `"from"` in its `capability` entry) and is checked on its own
  reference where it has one. All 39 families have one (2026-12-22): 27 sets of their own, the `notes-api` set shared
  by its ten siblings, `web-todo`'s by `web-todo-react` and `fullstack-bookmarks`' by `fullstack-bookmarks-py`.
  The six customer briefs that had no reference (`pantry-api`, `signups-api`, `openhours-lib`, `dupes-cli`,
  `hours-cli`, `countdown-page`) now have one under `.rig-check/<name>/reference/`, written from the brief and passing
  every hidden and quality test (`rig_check.py`); their `bench.json` keeps `reference_pending` for the folder the
  scorer copies.
- **Change-request rigs** (`<name>-change/`, the layout of `tasks-api-change`): a change brief for a small change to
  a family's REFERENCE product (`base/`), the family's hidden tests unchanged plus 4-6 for the change, its quality set,
  and a `reference/` with the change made. Each base passes every old test and fails every new one; each reference
  passes all (`NOTES.md` in each). Nine: `notes-api`, `wordstats-cli`, `textkit-lib`, `web-todo`, `accesslog-cli`,
  `roombook-api`, `league-api`, `splitbill-cli`, `numerals-lib` (the last five held out, as their bases are).
- **Two medium briefs** (`medium-1`: `tests/brief_medium.md` with an Interface added so it can be scored, PostgreSQL
  only when a database URL is configured; `medium-2`: a shop's stock and orders of the same size), 17 and 20 hidden
  tests, 6 quality each, each with a standard-library reference passing all and a `mutants.json` whose wrong copies
  fail the tests aimed at them (`NOTES.md`). The UI is held only to "`GET /` answers a page".

Change rigs and medium briefs say `"lane": "capability"` in `bench.json`: they belong to the frozen week's sixth slot
(the capability lane), not the five-arm rotation of small briefs. A change rig whose base family is held out is held
out too (`MEASURE=1`).

## How a benchmark is laid out

- `brief.md` - what the harness is given. Each brief has an **Interface**
  section stating what a user or a client program meets: the labels on a
  page's controls, a service's endpoints and its `start.sh`, the module a
  program runs as, the package a library is imported as. That is all the
  hidden tests rely on, so any implementation of the brief can pass them. A customer brief
  (above) has none, and its tests find what the brief leaves open.
- `bench.json` - the kind of product and the runner.
- `hidden/` - the tests. Never copied into a workspace and never in the
  image (the image copies only `src/`).
- `capability/` - the added held-out tests, scored apart (above); `capability-breaks.json` - the broken references
  that prove each one can fail.
- `base/` - a brownfield bench only (`"base"` in `bench.json`): the product the run starts from.
- `reference/` - a small implementation that must score 100%. It proves the
  hidden tests are right before they are used to judge anything; a hidden
  test the reference fails is a bug in the test.

## Running one

```
LOOP_USER=... LOOP_PASSWORD=... scripts/loop/loop.sh bench web-todo   # start a run from the brief
scripts/loop/loop.sh score                                            # when it finishes: score it
```

`score` copies the product out of the run's workspace, starts it the way its
brief says (a static server for a page, `start.sh` for a service, `python -m`
for a program, an import for a library), runs the hidden tests against it and
writes `data/bench/<run>.json`.

`score` also records what the harness itself concluded - the run's status and
its locked acceptance suite's last result - and marks a **false acceptance**: a
run the harness finished whose product fails hidden tests. `loop.sh
bench-report` (`scripts/bench/report.py`) totals them per benchmark; the
false-acceptance rate, not the mean score, says whether a finished run can be
handed over unread.

`loop.sh mutate [run] [n]` (`scripts/bench/mutate.py`) measures the run's own
locked suite: it makes n small changes to the product's source (a comparison
turned round, a condition flipped), runs the suite the way the harness does,
and counts how many it catches. That is a floor on how well the tests check
what they check; a requirement no test checks shows up only as a false
acceptance.

To check a benchmark itself, score its reference:

```
python scripts/bench/score.py benchmarks/<name>/reference benchmarks/<name> /tmp/out.json   # inside the worker
```

## The improvement loop's gate

A run is **clean** when its product scores 100% on the hidden tests and the run
needed no harness fix. Any harness fix resets the current stage's count.

1. `web-todo`: two consecutive clean runs.
2. `notes-api`, `wordstats-cli`, `textkit-lib`: one clean run each.
3. `fullstack-bookmarks`: two consecutive clean runs.
4. `tests/brief_medium.md`, audited by hand as before, then `tests/brief_high.md`.

**Rig hazard (12-11):** most families' `hidden/conftest.py` and `quality/conftest.py` start the service with `stdout=subprocess.PIPE` and never read it; a product that logs heavily fills the pipe and stops answering after about eighteen requests, and the score then reads the rig, not the product (seen on `pantry-api`, fixed there, LF.2184). A service rig must write the output to a file.
