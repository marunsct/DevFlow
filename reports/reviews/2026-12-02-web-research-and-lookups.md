# Web research and lookups: what they do today, what they are worth, and the smallest design for launch

Date: 2026-12-02, about 11:00 JST. Part of the four-part deep review. Read-only: nothing in `src/`, `tests/`, Docker,
the runs, the models or git was changed. Evidence: `docs/STATE.md`, `docs/PRODUCT.md`, `docs/measuring.md`,
`docs/owner-decisions.md`, `reports/audits/2026-11-30-measure-batch.md`, the 28 batch product reviews and the 3
re-run reviews, the KPI records in `data/kpi/` and the scores in `data/bench/`, the three earlier research reports
(`reports/research/2026-11-24-agents-that-work-like-a-team.md`, `2026-11-25-fixers-context-and-lookups.md`,
`2026-11-25-open-source-web-search.md`), two audits (`2026-11-25-deep-review-silent-mechanisms.md`,
`2026-11-26-tool-review.md`), and the code named in each section.

What I could not read: the run workspaces and transcripts live in the Docker volume `appdata`, and this review was
told not to touch Docker. So per-run `.harness/dependency-gate.json`, `.harness/stack-facts.json` and the ledger lines
"lookup gate - T1" and "T4 registry versions before drafting" were read from the code that writes them and from
reports that quote them, not from the batch runs themselves. Where a number rests on that, it says so.

## Executive summary

**1. The harness already does more outside research than any open-source harness I can find, and almost all of the
value comes from the part that is not "web research" at all.** Five layers exist:

| Layer | What it is | State | Value seen |
|---|---|---|---|
| A. Package metadata (registries, toolchain fit, stack facts, version hold, advisories, dependency gate) | facts read by the harness from each ecosystem's registry, OSV and endoflife.date | built in, always on | High. It ended Rust's four 0/9 runs, C#'s NU1202 rounds and the 267-minute invented Ruby gem version |
| B. Pack knowledge (pins, golden example, known errors, release families) | hand-written, tested, offline | always on | High, but it reaches the model mostly after the failure |
| C. Harness-side stuck lookup (T1-T3; T4 off) | Stack Exchange, GitHub issues, Context7, SearXNG, asked by the harness | on in every run | Low and unproven: fires seldom, closed a defect in two documented cases |
| D. Web tools offered to the model | `search_the_web`, `read_web_page`, `research`, `read_docs` | on in every run | None. 0 calls in the batch; 0 in 4,192 earlier offers |
| E. Built, off, never run | API cards, usage notes from the installed package, lookup at first sight, framework guidance, product research, tools by measured tier | off | Unknown: 0 runs each |

**2. In the Measure batch (28 runs), no hidden test was lost to a missing or wrong lookup.** Version, pin or
API-drift faults appeared in 4 of 28 runs (Java 2 of 2, Rust 1 of 2, web-todo-react 1 of 2; 0 in the other eleven
families). They cost time, not score: about 70 minutes on Rust, about 60 on React, and fix rounds on Java, the
slowest notes-api family (median 111 active minutes against 58-88 for the others). The two runs that did lose hidden
tests failed on a database connection shared across threads and on a service that never started: neither is a
research gap.

**3. Web research is not on the critical path to launch.** The launch scope the owner fixed on 11-18 is a private
beta on Python and JavaScript small services, other stacks experimental. On those stacks the batch shows one
version fault (a prose "version" in a drafted `package.json`), already fixed deterministically (LF.1876-1879). What
the local model lacks most (long-context handling, test design, reproducing an error before fixing it) is not fixed
by any lookup.

**4. Where research would help is narrow and specific: release lines newer than the model's training.** The harness
itself moves products onto such lines (the Java pack pins Spring Boot 4.1.3 since 11-29 for advisory reasons; the
registry offers `sqlx 0.9.1`). The model then writes the older API from memory. The fix that matches the evidence is
offline and deterministic first: tell the writer at the write, from pack data and the installed package, not from a
web page.

**5. Recommended design, in order (section 4):**

| # | Item | Build effort | Why first |
|---|---|---|---|
| R1 | Stop offering web tools to a model measured never to call them (`WEB_TOOLS_BY_MEASURED_TIER`, built) | none: a setting | removes about 3,300 characters a request and three dead switches from every run |
| R2 | Names from an older release line refused at the write, with the pack's known cause | S-M | the Java fault recurred in 2 of 2 batch runs although the pack already holds the answer |
| R3 | A drafted manifest writes ranges, never an exact pin, unless the brief states one | S | prevention for the Rust case; LF.1903-1905 only repair it after a failed install |
| R4 | Measure the two offline, built items: usage notes from the installed package, then API cards | runs only (2 on / 2 off each) | both built 11-25, 0 runs since; the first needs no network |
| R5 | Run the stale-knowledge family once per fix bundle | runs only | it exists (`data/bench/notes-api-stale-knowledge`) and has 0 scored runs |
| R6 | Launch default for "Internet lookups": "when stuck", allow-listed sources only | S | privacy and prompt-injection surface, at no measured cost |

**6. Drop or park:** `WEB_TOOLS_OFFERED` and `WEB_TOOLS_AFTER_TWO_FAILED_FIXES` for the local model, product research
(HK.10), framework guidance for advisers (HK.9), the browser fallback (KS.8), a paid search key, the local
documentation tier (KS.9) until after launch, and general-engine search through SearXNG.

**7. Two documentation faults found.** `docs/STATE.md` says in "Switches" that `WEB_LOOKUP_WHEN_STUCK` "is off and
set per run", and in "Next actions" that it is on for every run; the compose file and all 28 batch runs have it on.
The docstring of `graph/web_tools_after_two_failed_fixes.py` says "off in the compose file until measured";
`docker-compose.yml` line 89 defaults it to on.

---

## 1. What the harness does today, and what the evidence says

### 1.1 The five layers, where each is switched, and who receives it

| Layer | Mechanism | Code | Switch | Reaches |
|---|---|---|---|---|
| A | Registry versions before a manifest is drafted (ledger line "T4 registry versions before drafting") | `graph/registry_versions.py` | `REGISTRY_VERSIONS_BEFORE_A_MANIFEST`, built in; follows `PACKAGE_LOOKUP_ENABLED` (compose: true), not the run's lookup choice | the drafting request for each manifest |
| A | Release that fits this toolchain (rustc, .NET, Node, Python, PHP, Ruby, Go) | `tools/release_fit.py`, `tools/package_registry.py` | built in | stack selector, architect, drafting |
| A | Stack facts sheet `.harness/stack-facts.json` | `stacks/stack_facts.py` | built in | selector, architect, drafting, every fixer (two lines), release gaps |
| A | Version hold: a scaffold pin is not moved back | `stacks/scaffold_pins.py` (LF.1780-1782) | built in | drafting, builders, fixers; a manifest is put back |
| A | Brief's release line wins over the pack's pin | `stacks/stated_releases.py` (LF.1311) | built in | scaffold |
| A | Exact pin loosened after the installer rejects it | `stacks/exact_pins.py` (LF.1903-1905, deployed 12-02) | built in | Cargo and npm only |
| A | Advisories and support dates after each install | `stacks/advisories.py`, `tools/osv.py`, `tools/support_dates.py` | built in | security reviewer, release gaps |
| A | Dependency gate: unknown or under-14-day packages refused; install hosts allow-listed | `tools/dependency_gate.py`, `tools/install_egress.py` | built in | every install; `.harness/dependency-gate.json` |
| B | Pack pins, golden example, known errors, release families | `stacks/packs/*`, `stacks/known_errors.py`, `stacks/contract.py` | built in | golden example to stages that write or fix; known errors to a defect or diagnostic that carries the error text |
| C | Stuck lookup T1 (a failed fix and an error line), T2 (install failure the registry does not explain), T3 (build error recurring across rounds) | `graph/stuck_lookup.py`, `graph/stuck_research.py`, `tools/lookups.py` | `WEB_LOOKUP_WHEN_STUCK` (compose: on); per run "Internet lookups" off / when stuck / always | the fixer's request, as a note |
| C | T4 lookup at first sight for a library's error | same | `LOOKUP_AT_FIRST_SIGHT`, off, 0 runs | first fixer |
| D | `search_the_web`, `read_web_page` offered to stages | `tools/web_search.py`, `tools/page_reader.py` | `WEB_TOOLS_OFFERED` (on), `WEB_TOOLS_AFTER_TWO_FAILED_FIXES` (on) | most stages |
| D | `look_up_package`, `read_docs`, `module_exports`, `research` | `tools/docs.py`, `tools/research_tool.py` | offered by role; `DOCS_LOOKUP_ENABLED` true | most stages |
| D | Official MCP documentation servers found in the MCP Registry | `tools/mcp_registry.py`, `tools/mcp_tools.py` | `HARNESS_MCP_DISCOVERY` true, `HARNESS_MCP_SERVERS` empty | nobody: the tool review found no MCP tool offered in 7,107 requests; the path is untested |
| E | API cards for release lines newer than the model's training | `stacks/api_cards.py`, `tools/versioned_docs.py` | `API_CARDS_FOR_NEWER_RELEASES`, off; also needs the model's knowledge cutoff, and never fires without it | builders, fixers |
| E | Usage notes from the installed package (signature and docstring, read statically) | `analysis/installed_usage.py` | `USAGE_NOTES_FROM_THE_INSTALLED_PACKAGE`, off | refused edits, fixers |
| E | Framework guidance for advisers; product research; condensed lookup notes | `stacks/framework_guidance.py`, HK.10, `STUCK_LOOKUP_CONDENSED` | off | advisers, product manager, fixers |

Guardrails already in place, and good: one outbound gate that strips the product's private words from every query
and records each one (`tools/outbound.py`); a page reader that refuses private, loopback and link-local addresses,
pins the connection to the checked address, and obeys robots.txt (`tools/page_reader.py`); fetched text labelled as
data, capped, and stripped of tool-call shapes and chat-template tokens (`tools/untrusted_text.py`); a shared cache,
per-source rate buckets and daily caps (`tools/lookup_store.py`, `tools/lookup_service.py`); the product's own
commands run in a sandbox with no network except installs, which reach only allow-listed registries.

### 1.2 Did it fire? The Measure batch

From `data/kpi/` for the 26 batch runs that have a record (Java 2 and Rust 2 have none):

| Measure | Result |
|---|---|
| Runs with `WEB_LOOKUP_WHEN_STUCK`, `WEB_TOOLS_OFFERED`, `WEB_TOOLS_AFTER_TWO_FAILED_FIXES` on | 26 of 26 |
| Runs in which the model called `search_the_web`, `read_web_page`, `research` or `read_docs` | 0 of 26 |
| Runs in which the model called `look_up_package` | 3 of 26 (Hono 1, JS 1, textkit-lib 1) |
| Runs in which the two-failed-fixes offer fired | 3 of 26 (web-todo-react 1 and 2, Ruby 2); no web call followed |
| Tool schemas as a share of the prompt | 9.7% to 16.8% per run |
| Runs in which the harness-side stuck lookup fired | not recorded: `WEB_LOOKUP_WHEN_STUCK` has no firing signal in the KPI record ("no signal" in `docs/measuring.md`) |

The last row is a measurement gap in itself. FX.11 writes a ledger record for every fixer shown ("looked up", or the
gate that stopped it), but the count does not reach `switches_fired`, so the register cannot say whether the one
lookup that is on by default did anything in 54 runs.

Earlier evidence, from the reports:

| Period | Fired | Outcome |
|---|---|---|
| 39 runs, 11-22 to 11-25 | 78 lookup records, about 37 of them T1 or T3 | one run closed a defect on the fix after its lookup (notes-api-go 13) |
| 21 runs (silent-mechanisms audit, 11-25) | 67 lookup events | not followed to outcome |
| Before HK.3 | 9 looked-up defects | 2 fixed afterwards |
| notes-api, 11-20 | first real T1 | a 20-digit id overflow, open 4 times, fixed after the lookup; the query was wrong at first (LF.1194-1195) |
| notes-api-rust, 11-23 | 3 | "closed nothing on their own" |
| Two medium runs, 11-25 | 0 | no defect carried an error line to search; 571 requests offered the tools, 0 calls |
| Web tools offered to the model, 26-40 runs | 4,192 offers of the web pair, 2,040 of `research` | 0 calls |

So: layer D never fires; layer C fires about twice a run on small briefs and has two documented wins; layer A fires
on every run.

### 1.3 Did it change an outcome, cost time, or cause harm?

**Helped (layer A, documented).**
- Rust: four 0/9 runs ended when Cargo was told to choose releases its toolchain builds (LF.1277) and the registry
  reader offered the newest release that fits. Since 11-23: 8 of 10 Rust runs scored 9/9 (one of the two losses was before that fix).
- C#: NU1202 every round on one run; after LF.1248 and the stack facts, 16 of 16 C# runs since 11-20 scored 9/9 and
  the first run with stack facts delivered in 40 minutes.
- Ruby: an invented gem version cost 267 minutes; registry versions before drafting were built for it. 11 of 11 Ruby
  runs since scored 9/9.

**Harmed or cost time.**

| Case | Family | Cause | Cost | State |
|---|---|---|---|---|
| EF Core 11 offered on net8.0 | C#, 11-24 | the NuGet lookup read only the six newest releases and fell back to the newest | several rounds | fixed, LF.1248 |
| `thiserror = "=2.0.17"` against `sqlx 0.9.1` | Rust, batch round 2 | an exact pin in the drafted manifest; the fixers were shown Cargo's reason and did not act | about 70 minutes with nothing installed; 127 minutes against 84 in round 1 | repaired after the fact by LF.1903-1905; the learning run of 12-02 had no conflict (81 minutes) |
| "Latest compatible with React 19" written as a version; test libraries dropped | web-todo-react, batch round 1 | the manifest draft; the version hold read prose as newer | about 60 minutes; 213 against 64 in round 2 | fixed, LF.1876-1879 |
| Jackson 2 imports on Spring Boot 4 | Java, batch rounds 1 and 2 | the pack moved its pin to 4.1.3 on 11-29 (3.x carries critical advisories); the model writes the 3.x API | "fix rounds"; 14 fix stages in round 1 against a family median of 5 | open; the pack holds the cause and it recurs |
| Lookup query built from the harness's own wording | notes-api, 11-20 | query construction | one wasted lookup | fixed, LF.1194-1195 |
| A resumed stage sent the same query ten times in eleven minutes | date not checked | once-per-run record lost between Redis and files | request budget | fixed, LF.1505 |

Who wrote the `=2.0.17` pin (the model from the registry section, or from memory) I could not confirm without the
run's transcript. It matters for R3: if the registry section's wording invites an exact pin, the fix belongs there.

**Count per family in the batch** (version, pin or API-drift faults named in the batch report or the run's review):

| Family | Runs | Runs with such a fault | Hidden tests lost to it |
|---|---|---|---|
| notes-api-java | 2 | 2 | 0 |
| notes-api-rust | 2 | 1 | 0 |
| web-todo-react | 2 | 1 | 0 |
| notes-api, -csharp, -go, -hono, -js, -php, -ruby, wordstats-cli, textkit-lib, fullstack-bookmarks, tasks-api | 22 | 0 | 0 |
| **All** | **28** | **4** | **0** |

The Java re-run of 12-02 (9/9 in 128 minutes) notes "request bodies it could not read cost the early rounds", which
is likely the same Jackson gap; I count it as probable, not confirmed.

Hono and C#, named in the brief as past problem packs, were clean in the batch: 4 of 4 runs at 9/9 and 8/8. Their
earlier faults (`createClient` from `hono/testing`, status 204 with a body, NU1202) were answered by pack known
errors and the fit check, not by web research.

### 1.4 The Java case, because it is the pattern to design for

The Java pack already contains everything a web search would return:
`stacks/packs/java_spring_api.py` has a Spring Boot 4 golden example that imports `tools.jackson.*`, and known
errors for `package com.fasterxml.jackson.databind does not exist` and `package com.fasterxml.jackson.core` with the
right replacement. Spring's own announcement confirms the rule the pack states: the package and group change from
`com.fasterxml.jackson` to `tools.jackson`, except `jackson-annotations`, which stays.

It still recurred in 2 of 2 batch runs. The reason is delivery, not knowledge:
- the golden example is shown before the code is written, and the model writes the import it remembers anyway;
- the known error is attached only once a defect or a diagnostic carries the compiler's text, which is a build and
  a test round later, and then once per file;
- the unit tests, written by another stage, made the same mistake in both rounds.

A lookup would be slower than the pack and say the same thing. What is missing is a check at the moment of the
write. That is R2.

## 2. For a launch: which gaps research fixes, and which it does not

### 2.1 Gaps research can fix

| Gap | Evidence here | Best source | Web needed? |
|---|---|---|---|
| Current versions; versions that do not exist | Ruby 267 minutes; React prose version | registry | No: package metadata, already on |
| A release that needs a newer runtime | Rust 0/9 four times; C# NU1202 | registry fields | No: already on |
| API of a release line newer than the model's training | Java Jackson 3, 2 of 2; Hono `testClient`; `sqlx 0.9`; Alembic call signature on a medium run | pack data first, then the installed package's own files, then versioned documentation | Only the last step |
| Version pairs that break each other | passlib 1.7.4 with bcrypt 5 (earlier gate run) | the library's issue tracker | Yes: T1/T3 |
| Known advisories and end of support | Spring Boot 3.x | OSV, endoflife.date | No: already on |
| A library's error with a known answer | `'SQLiteTypeCompiler' object has no attribute 'visit_ARRAY'` | issue tracker, Stack Exchange | Yes: T4, off |

Published work points the same way and was already cited in the repo's research: on API changes after a model's
cutoff, documentation in the prompt recovers much of the loss, short exact documentation for the version in use
helps most, and poorly matched retrieved text lowers results on well-known APIs. GitChameleon 2.0 (328
version-conditioned Python problems, executable tests) reports baseline success of 48-51% even for enterprise
models, so this gap does not close by itself with a stronger model.

### 2.2 Gaps research does not fix

These are where the batch actually lost score, verdicts and time:

| Gap | Batch evidence | Why a lookup does not help |
|---|---|---|
| Long-context handling | the medium run: a lead at 168,846 characters against a 77,271 target looped for 160 steps | the answer is in the request already; more text makes it worse |
| Test design | 20 Java unit tests shipping red (a mock never registered); 12 JS unit tests set aside; suite strength 0.25-0.42 on three runs | a reasoning fault about the product's own code |
| Concurrency and state | notes-api 1 (4/9): one SQLite connection across threads | found by a probe, not by a search |
| No reproduction before a fix | the 11-25 medium run: no fixer ever saw the exception | there is no error to search |
| Re-plans breaking a green suite | PHP 2, Ruby 2 | harness control flow |
| Silent edge losses, wrong verdicts | textkit-lib 1, Java re-run | verdict logic |
| The model not calling tools | 0 calls in every count | it is a behaviour, not a knowledge gap |

### 2.3 Should web research be on by default?

Split the question by layer, because the answer differs:

| Layer | Default for launch | Roles and stages | Reason |
|---|---|---|---|
| A package metadata | on, not user-switchable (as now) | selector, architect, drafting, fixers, release | measured value; it is the same traffic an install makes |
| B pack knowledge | on | writers and fixers | offline, tested |
| C harness-side lookup, T1-T3 | on at "when stuck" | fixers only | cheap, bounded (once per error per run), two documented wins, no measured harm since LF.1505 |
| C T4 first sight | off until measured | first fixer | plausible for medium briefs; 0 runs |
| D web tools offered to the model | off for a model measured never to call them; one `research` tool for a model measured to use it | none on the local model | 0 calls; 3,300 characters of schema a request |
| E usage notes, API cards | off until each has its 2 on / 2 off | builders, fixers | the most promising, unmeasured |
| Advisers' framework guidance, product research | off | none | adds brief-external scope; hidden tests cannot score it |

So: **yes to harness-run research at fixed points with fixed sources; no to model-driven browsing.** The new-run
form's default of "always" (owner, 11-23) should become "when stuck" for the beta: on the local model "always" adds
only tool schemas that are never used, and for an invited user it widens what may leave the machine.

Guardrails for the beta, with what exists and what is missing:

| Guardrail | Exists | Missing or to decide |
|---|---|---|
| Offline sandbox for product commands | yes; installs only, to allow-listed registries | none |
| Source allowlist for lookups | partly: official APIs first, then SearXNG general engines and any page | for the beta, restrict lookups and page reads to an allowlist: registries, OSV, endoflife.date, Stack Exchange API, GitHub API and raw, Context7, the frameworks' own `llms.txt` hosts. Drop general engines: they are blocked or irrelevant anyway (the 11-25 research) and they are the widest injection surface |
| Caching, single-flight, rate caps | yes (Redis with file fallback, token buckets, daily caps) | a free Stack Apps key and a no-scope GitHub token are still an owner action in `docs/STATE.md` |
| Size caps | yes: per source and per note | keep the note at one short section; never raw pages |
| Prompt injection from fetched text | yes: labelled as data, tool-call shapes and template tokens removed | a lookup note should never be able to name a command to run or a package to add without the dependency gate seeing it; the gate already covers installs. Add a test that a fetched "install X" reaches a fixer only as quoted text |
| Privacy of the brief | yes: private words stripped at one gate, each query recorded | show the user the run's outbound queries on the run page (the records exist); state in the beta notes that error lines go to Stack Exchange and GitHub when lookups are on |
| "Off" really means off | yes for C and D; registries stay on | say so in the form: an air-gapped install needs a registry mirror (`INSTALL_ALLOWED_HOSTS`) |
| Supply chain | yes: dependency gate, 14-day minimum age | none |
| MCP documentation servers | discovery on, never exercised | set `HARNESS_MCP_DISCOVERY` off for the beta or test the path; an untested outbound path should not ship enabled |

## 3. How other harnesses handle it

Verified online for this report unless marked.

| Approach | Who | What it is | What it says for this harness |
|---|---|---|---|
| Model-driven web search with a paid key | OpenHands (Tavily), Cline, gpt-researcher (from the repo's 11-25 research, read in source then; not re-read today) | the model decides when to search | fails here by measurement: 0 calls. Fits a hosted model, not a local 35B |
| No search at all | SWE-agent, Aider (`/web <url>` reads one page), Roo Code (same source, not re-read) | the repository and the tests are the only truth | supports dropping layer D |
| Documentation server over MCP | Context7: `resolve-library-id` returns an id with the versions it holds; the documentation tool (`get-library-docs`, renamed `query-docs` in newer releases) takes the id and a topic; hosted at `mcp.context7.com` or run with `npx` | the model calls two tools in sequence | the harness already calls Context7 itself, pinned to a listed version (`tools/versioned_docs.py`), which is the right shape for a model that does not call tools. Note the tool rename: pin the API the code speaks and probe it in `loop.sh ready` |
| Knowledge loaded by trigger, not by search | OpenHands skills (formerly microagents): knowledge skills loaded only when a prompt contains a trigger word, repository skills always on, a path-based trigger for matching files; Anthropic's Agent Skills: a short `SKILL.md` with a description, the body and reference files loaded only when relevant | curated, offline text, injected when a keyword or path matches | this is what stack packs' known errors are, keyed on error text. The missing trigger is the path and content of a file being written (R2) |
| Pre-baked templates and version tables | this harness's packs; the same idea as scaffolding tools | pins that were installed and tested together | already the strongest layer; keep growing packs rather than search |
| Deterministic migration recipes | OpenRewrite's Spring Boot 4 recipes (`org.openrewrite.java.spring.boot4.UpgradeSpringBoot_4_0`); community reports say the Jackson 3 imports still needed a manual pass | codemods, not prose | a pack-declared rename table is the same idea at the size this harness needs |
| Documentation index local to the tool | Cursor's indexed docs, a local doc store (not verified today; described from memory) | retrieval over a local copy | KS.9 in the repo's plan; worth it only at scale, after launch |
| Documentation written for models | `llms.txt` indexes published by frameworks | the framework's own, current text | already read by `tools/docs.py` for 18 named frameworks |

The common point in what works for weaker models: **the harness or the tool decides what knowledge to inject and
when, from curated or version-pinned sources; nobody relies on a small model choosing to search.** This harness
reached the same conclusion on 11-20 and built for it. It is ahead on package metadata and outbound safety, level on
versioned documentation, and behind only on the trigger: knowledge arrives after the failure instead of at the
write.

## 4. The plan: the smallest design that raises pass rate and cuts fix rounds

Principle: prefer, in this order, a deterministic check from pack data, the installed package's own files, a
version-pinned document, and only then a search. Each step down is slower, less reliable and wider open.

### R1. Stop offering web tools to a model measured never to call them

- **What:** turn `WEB_TOOLS_BY_MEASURED_TIER` on (built, LF.1307 and LF.1542). The local model's kept runs are far
  past the bar (300 offers, 0 calls). `WEB_TOOLS_OFFERED` and `WEB_TOOLS_AFTER_TWO_FAILED_FIXES` then add nothing
  on this model.
- **Effort:** a setting and a deploy at a run boundary. No build.
- **Measure:** request characters per stage (about 3,300 fewer where the pair is offered, 855 for `research`);
  hidden score held over the next learning runs; `loop.sh effects` TR.8 line.
- **Risk:** none measured. It is an efficiency change, so it stays behind its switch and goes off on any hidden loss.

### R2. A name from an older release line is refused at the write, with the pack's cause

- **What:** a pack declares, per release line, names that belong to another line and what replaces them (for the
  Java pack on line 4: `com.fasterxml.jackson.databind` and `.core` to `tools.jackson.*`, annotations excepted; the
  data is already in `SPRING_4_KNOWN_ERRORS`). The write tool, for product and test files alike, answers a write
  that contains such a name with the cause, as it already answers a missing import. No stack name in the mechanism;
  the table lives in the pack. Reuse the known-error wording so there is one source.
- **Also check, before building:** whether the unit-test author's request carries the golden example's test file. If
  not, that is a smaller fix to make first.
- **Effort:** S-M. One pack field, one check in the write path, tests proven to fail on the old code, and
  `verify_packs` on the Java pack.
- **Measure:** on notes-api-java, 2 runs: compile defects naming a `com.fasterxml` package (batch: both runs);
  fix stages (batch round 1: 14; family median 5); active minutes (family median 111; target 90 or less); hidden
  score held. Then the same table for any pack whose pin is newer than the model: review Hono, NestJS and Rust packs
  for entries.
- **Why not a lookup:** the pack already knows; a lookup would say the same thing later and less reliably.

### R3. A drafted manifest writes ranges, not exact pins

- **What:** when a manifest is drafted or rewritten, a dependency the brief does not pin exactly is written as the
  ecosystem's ordinary range on the release shown (`2.0`, `^2.0.17`), and an `=` pin the brief did not ask for is
  normalised by the harness at the write. The registry section's wording should say "at least" rather than present
  one number to copy. Per-ecosystem syntax belongs in the existing manifest table.
- **First:** read the Rust round 2 transcript to confirm where `=2.0.17` came from (not possible in this review).
- **Effort:** S.
- **Measure:** installs that fail on a resolver conflict per run (`exact_pins` loosening count should go to 0);
  minutes from scaffold to first passing install on Rust and JS.

### R4. Measure the two built, offline knowledge items

- **R4a `USAGE_NOTES_FROM_THE_INSTALLED_PACKAGE`** (FX.10): signature and docstring from the installed files, read
  statically; no network for the core of it. 2 on / 2 off on one frozen version, on one Python and one TypeScript
  family (the launch matrix) and the medium brief. Kept when wrong-signature failures and repeat refusals fall with
  no hidden loss; removed if it adds more than 2,400 characters to a fixer with no fall (the register's own rule).
- **R4b `API_CARDS_FOR_NEWER_RELEASES`** (HK.7): needs the build model's knowledge cutoff, which only the settings
  page or the model card supplies; without it the switch never fires. Owner action: confirm the cutoff for
  `qwen3.6-35b-a3b` on Settings, Models. Then 2 on / 2 off on notes-api-java and the stale-knowledge family.
  Kept when API-missing defects fall; parked otherwise. If R2 already removes Java's faults, API cards are for
  stacks with no pack, and can wait until after launch.
- **Effort:** runs only: about 8 small runs for R4a, 4 for R4b, on two slots about a day.

### R5. Run the stale-knowledge family

It was built on 11-25 as the measuring family for exactly this subject and has 0 scored runs in `data/bench`. Add
one run of it to each learning cycle after a fix bundle that touches versions, packs or lookups. It is the only
family that can show whether R2-R4 work on a stack the model does not know; the 14 batch families are mostly ones it
knows well.

### R6. Launch defaults and one firing signal

- New-run form default "when stuck"; "always" kept for a hosted model measured to research.
- Lookup and page sources restricted to an allowlist for the beta (section 2.3); `HARNESS_MCP_DISCOVERY` off until
  the path has been exercised once.
- A firing signal for `WEB_LOOKUP_WHEN_STUCK` in the KPI record: looked up, and closed by the next fix, per run,
  from the FX.11 and HK.4 ledger records that already exist. Without it the one default-on lookup cannot be kept or
  removed on evidence.
- The run page lists the run's outbound queries (the `outbound` records exist).
- Correct the two documentation faults in the executive summary, item 7.
- **Effort:** S in total.

### Order, effort and proof

| Order | Item | Effort | Proof it worked | Blocks launch? |
|---|---|---|---|---|
| 1 | R1 tools by measured tier on | setting | characters per request down, hidden held | no |
| 2 | R6 defaults, allowlist, firing signal, doc fixes | S | a T1 count per run in `effects` and the KPI record | yes, for the privacy and allowlist parts only |
| 3 | R2 older-line names refused at the write | S-M | Java fix stages and minutes down in 2 runs | no (Java is experimental at launch) |
| 4 | R3 ranges, not exact pins | S | resolver conflicts 0 | no |
| 5 | R5 stale-knowledge family in the cycle | runs | a baseline score | no |
| 6 | R4a usage notes measured | runs | wrong-signature failures down | no; helps medium briefs |
| 7 | R4b API cards measured | runs, plus the owner's cutoff | API-missing defects down on the stale family | no |

Items 1-4 fit one fix bundle of two to three days of building beside the other reviewers' items; items 5-7 are runs
that ride on the learning cycle. Nothing here should delay the release candidate for the Python and JavaScript
matrix: on that matrix the batch shows no open research fault.

Expected effect, stated honestly: **hidden pass rate on the small families will not move** (it is 26 of 28 with
neither loss a research fault). The gain is time and fix rounds on Java and Rust (roughly 30-70 minutes a run when
the fault occurs, 3 of 4 runs in those two families), and robustness on stacks newer than the model, which the
stale-knowledge family will show for the first time. On medium briefs the likely gain is from R4a, and it is
smaller than the gains from the context and evidence work the other reviewers cover.

### What to drop

| Drop or park | Why |
|---|---|
| `WEB_TOOLS_OFFERED`, `WEB_TOOLS_AFTER_TWO_FAILED_FIXES` on the local model | 0 calls in every count; the second fired in 3 batch runs and 11 of 53 overall with no call after it |
| `PRODUCT_RESEARCH` (HK.10) | cannot be scored by hidden tests, risks added scope, sends brief-derived queries out; not a launch feature |
| `FRAMEWORK_GUIDANCE_FOR_ADVISERS` (HK.9) | the deep review already found advisers adding rules the brief does not state; this feeds that |
| Browser fallback for pages (KS.8) and a paid search key | no measured need; official APIs answer |
| Local documentation tier (KS.9) | right at scale, wrong before launch |
| General search engines through SearXNG | blocked or irrelevant by the repo's own measurement, and the widest injection surface |
| `STUCK_LOOKUP_CONDENSED` | an extra model call on a path with two known wins; revisit only if T1's signal shows notes ignored |
| `LOOKUP_AT_FIRST_SIGHT` (T4) before launch | park, do not delete: measure it with R4a on the medium brief |
| MCP discovery as shipped | on by default, never exercised; off until tested |
| More prompt wording asking the model to search | measured useless |

## 5. Cross-cutting notes for the other reviewers

- **Context:** tool schemas are 10-17% of every prompt in the batch; R1 is a small part of that, the rest is theirs.
- **Packs and version policy:** the Java pack's move to Spring Boot 4.1.3 traded an advisory problem for a
  knowledge problem. That trade is right (shipping known critical advisories is worse), but each pack pin that is
  newer than the build model should carry its older-line table (R2) in the same change. Worth a rule in
  `docs/HANDOVER.md` beside "scaffold-check pack changes".
- **Unit tests shipping red** (Java 20, C# 2-3, JS 12 set aside) is the largest cause of "known defects" verdicts in
  the batch and is not a research problem, except for the Jackson imports inside Java's tests.
- **Measurement:** of the eight "Internet lookups" switches in the register table, none has a completed on/off comparison;
  three are on with no off arm and five are off with no run. The group should not grow until R4-R6 give it numbers.
- **Launch scope:** if Java, Rust, C# and Go stay "experimental" at launch, say so at intake with the measured time
  (Java median 111 active minutes, 15 of 18 full scores since 11-20), so a slower run on those stacks is expected.

## Sources

Verified online today:
- Spring: Jackson 3 support, package change to `tools.jackson` with `jackson-annotations` unchanged:
  https://spring.io/blog/2025/10/07/introducing-jackson-3-support-in-spring/
- OpenRewrite Spring Boot 4 recipes: https://docs.openrewrite.org/recipes/java/spring/boot4/migratejacksonbomproperty
- Context7 (tools, versions listed per library, hosted endpoint): https://github.com/upstash/context7
- OpenHands skills, formerly microagents (keyword, path and repository triggers):
  https://docs.openhands.dev/overview/skills and https://docs.openhands.dev/overview/skills/keyword
- Anthropic, Agent Skills and progressive disclosure:
  https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills
- GitChameleon 2.0 (328 version-conditioned problems; 48-51% baseline): https://arxiv.org/abs/2507.12367

Taken from the repository's earlier research and not re-read today: the 26-project search comparison
(`reports/research/2026-11-25-open-source-web-search.md`), RustEvo2 and the API-documentation studies
(`reports/research/2026-11-24-agents-that-work-like-a-team.md`, `2026-11-25-fixers-context-and-lookups.md`).
Cursor's documentation indexing is described from memory and marked so in the table.
