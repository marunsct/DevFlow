# Tools and Models

## Frameworks

### Python 3 standard library (csv, argparse, json, sys) (framework)
- **Capability:** Covers every required feature with no additions: `csv` module handles delimiter detection (`csv.Sniffer`, with a comma/semicolon fallback) and honours quoted fields so commas inside quotes do not split a column; `argparse` gives the `python -m csvsum <file>` entry point with the `--json` flag; `json` emits the machine-readable summary; catching read/parse errors and exiting non-zero via `sys.exit` gives the short-error behavior with no traceback.
- **Compatibility:** Perfect: the brief mandates Python 3 standard-library-only so the tool is copyable to other machines; the repository is empty (only `.gitignore`), so no existing dependencies constrain the choice. `csv.Sniffer` is the standard-library mechanism for automatic delimiter detection between comma and semicolon files.
- **Quality:** Mature, stdlib-maintained modules; `csv.reader` with `quotechar` handling is battle-tested for exactly this use case. Known edge cases (Sniffer failing on small or uniform files) are handled by a comma/semicolon fallback that the test suite can pin down.
- **Latency:** Irrelevant to the runtime choice — all options are local in-process work; CSV parsing of export-sized files is milliseconds.
- **Cost:** Zero: no packages, no registry fetches, nothing to install; runs on any machine with Python 3.
- **Privacy:** No network access, no telemetry, no third-party code; the CSV file never leaves the machine.
- **Licensing:** Python Software Foundation License — permissive, no restrictions on copying the tool.
- **Operational burden:** None beyond the code itself: no dependencies to patch, no lockfiles, nothing to install on target machines.
- **Alternative:** Click (or Typer) for CLI parsing — better ergonomics, but rejected: it is a third-party dependency and violates the standard-library-only constraint from the brief.
- **Replacement criteria:** Replace only if the brief's constraints change (e.g. third-party dependencies become allowed), or if `csv.Sniffer` proves inadequate for real export files in a way the fallback cannot cover.

## Model providers
_Not specified._

## Storage options

### None — stateless one-shot CLI (storage_options)
- **Capability:** Reads exactly one CSV file given as an argument, computes the summary in memory, prints it, and exits. No persistence, configuration, cache, or state is required; the deferred-scope list explicitly excludes persistence, databases, and network access.
- **Compatibility:** Matches the environment constraint that nothing long-running (database server, broker, cache) may exist; the tool needs no adapter because it stores nothing.
- **Quality:** n/a — no storage component exists or is proposed.
- **Latency:** n/a
- **Cost:** None.
- **Privacy:** The input CSV never leaves the local filesystem; no retention concerns because nothing is stored.
- **Licensing:** n/a
- **Operational burden:** None.
- **Alternative:** If persistence were ever added (out of current scope), the environment default would be an embedded database under `DATA_DIR` — e.g. SQLite via the standard-library `sqlite3` module, keeping the stdlib-only constraint intact.
- **Replacement criteria:** Revisit only if the product grows a requirement to remember results, configuration, or history across runs; stdlib `sqlite3` would then be the first option to evaluate.

## Queues and Job Systems
_Not specified._

## Authentication

### None — no authentication surface (authentication)
- **Capability:** The product is a single-user, local, one-shot command over a local file: no server, no network, no user accounts, no secrets, so there is nothing to authenticate.
- **Compatibility:** Consistent with the intake constraint that no service or network access exists or is allowed; the environment rule that a needed secret must have a dev default does not arise because no secret is needed.
- **Quality:** n/a — no authentication component exists or is proposed.
- **Latency:** n/a
- **Cost:** None.
- **Privacy:** Nothing is transmitted or retained, so no data-residency or retention policy applies.
- **Licensing:** n/a
- **Operational burden:** None.
- **Alternative:** None applicable; if this ever became a network service, a standard mechanism (e.g. API key via environment variable) would be designed then.
- **Replacement criteria:** Only if the product gains a network-facing or multi-user surface, which the intake explicitly defers.

## Observability
_Not specified._

## Testing tools

### pytest (testing_tools)
- **Capability:** Runs the automated pass/fail checks the intake requires: fixture CSV files under `csvsum/` (comma-separated, semicolon-separated, quoted-comma, missing-file, unreadable-file cases) invoked via `subprocess.run([sys.executable, '-m', 'csvsum', path])` from `csvsum/` so the exact brief invocation is tested; asserts on stdout, exit codes, and JSON parseability of `--json` output.
- **Compatibility:** pytest is on this environment's command allowlist and installs from public registries as a test-only dependency; it imposes nothing on the product, which stays standard-library-only.
- **Quality:** De facto standard for Python testing; strong subprocess and fixture ergonomics (`tmp_path`, `capsys`), clear self-reporting pass/fail with no human watching a screen.
- **Latency:** Negligible — the tool is a one-shot command; the full suite runs in seconds.
- **Cost:** Free, open source (MIT); installed only as a dev/test dependency, never shipped with the tool.
- **Privacy:** Local test execution only; no network or data handling beyond fixture files in the workspace.
- **Licensing:** MIT license — no restrictions.
- **Operational burden:** Low: a single `pytest` invocation, no services, no configuration; fixture CSVs are generated by tests or committed under `csvsum/`.
- **Alternative:** Standard-library `unittest` — zero third-party dependencies and strictly honors 'standard library only' even for tests, but more verbose for fixture management and subprocess assertions; viable if the owner reads the constraint as covering test code too.
- **Replacement criteria:** Switch to `unittest` if the owner rules that the standard-library-only constraint extends to test dependencies, or if installing pytest from a registry becomes impossible.

## Deployment options

### Copyable directory invoked as `python -m csvsum <file>` (deployment_options)
- **Capability:** The tool lives as a package directory `csvsum/` with a `__main__.py`, so the exact invocation `python -m csvsum <file>` works by running from that directory (or with `PYTHONPATH` pointing at its parent). No installation step: copying the directory to another machine with Python 3 is the whole deployment.
- **Compatibility:** Exactly matches the brief's invocation form and its 'copyable to other machines, standard library only' constraint; works in this headless environment because it is a one-shot command, not a service.
- **Quality:** Standard Python module-execution semantics; deterministic, no background processes, nothing left running.
- **Latency:** Plain interpreter startup plus file processing — milliseconds for export-sized files.
- **Cost:** Zero: no registry, no packaging, no hosting.
- **Privacy:** Fully local; no telemetry or update checks unless the code explicitly adds them (it should not).
- **Licensing:** Python Software Foundation License; the directory is freely copyable.
- **Operational burden:** Minimal: no install, no config files, no services to monitor; deployment is a file copy.
- **Alternative:** A pip-installable package (pyproject.toml + console script) — better distribution ergonomics, but the intake explicitly defers packaging/distribution beyond 'standard library only', so it is out of scope now.
- **Replacement criteria:** Adopt packaging only if the owner lifts the deferral on distribution and asks for `pip install`-style delivery or a console-script entry point.

## Selected Technology Stack
- **Language:** Python
- **Framework:** Python 3 standard library (csv, argparse, json, sys)
- **Frontend framework:** not stated
- **Database:** None — stateless one-shot CLI, no persistence
- **Testing framework:** pytest (test-only; product runtime stays standard-library-only)
- **Additional tools:** none
- **Kind of product:** cli

## Open questions
- Does the 'standard library only' constraint cover test code too, or only the shipped tool? The proposal uses pytest as a test-only dependency (it is on this environment's allowlist); if the constraint covers tests, the suite switches to stdlib `unittest` with no impact on the product.
- Minimum Python version is not stated in the brief. The proposal targets a recent Python 3.x (the environment's `python3`); confirm a floor (e.g. 3.9+) if the tool must run on older interpreters copied to other machines.
- How strictly must 'holds numbers' be interpreted? Python's `float()` accepts 'nan' and 'inf', which would pollute min/max/total/average; the spec stage should decide whether to reject non-finite values as non-numeric (DR-2 left this open beyond 'as the brief states it').
- Whitespace-only cells: DR-5 decided 'as the brief states it, nothing added', but the brief does not define empty, so the spec stage must fix whether whitespace-only counts as empty — this affects both empty-cell counts and numeric-column detection.

<!-- Generated from this stage's structured response. Editing this file does not change what the pipeline reads. -->
