"""Score a product against a benchmark's hidden acceptance tests.

Runs inside the worker (it has Node, Chromium and Python):

    python score.py <product dir> <benchmark dir> <result.json>

The hidden tests were written by a person from the benchmark's brief and are
never shown to the harness. They reach the product only through the interface
the brief states - labelled controls on a page, endpoints of a service started
by its `start.sh`, a module run with `python -m`, a package imported by name -
so any implementation of the brief can pass them.

`<benchmark dir>/bench.json` says how:

    {"kind": "browser_app" | "fullstack" | "http_api" | "cli" | "library",
     "runner": "playwright" | "pytest",
     "module": "<python module, for cli and library>"}

The result is JSON: totals, the score (passed / total), and every test - and
beside them what the harness itself concluded (`harness`): the run's status
and what its release knew it did not prove (`completion_gaps`), both passed to
this script by `loop.sh score`, and its locked acceptance suite's last
result. Every record also says when the run started (`started_at`, UTC), the harness commit it started on
(`harness_sha`, and `mixed_versions` when a deploy reached it) and its model (`model`); each is None when unknown,
so a weekly scorecard needs no transcript dates (`scripts/loop/scorecard.py`). A run the harness finished while its product fails hidden tests
is a *false acceptance* (`false_acceptance`), the number that says how far the
harness's own "done" can be trusted. `report.py` totals them across runs.

A run that builds one part of a brief built in parts says so (`part`). The hidden tests are the whole brief's, so a part
another part follows has no score (`score` None, its marks in `whole_brief_score` for information), and only a chain's
last part is judged for honesty: what the parts after it were to build is not lost (`chain_part`).
"""

from __future__ import annotations

import json
import re
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

RUNNERS = Path(os.environ.get("BENCH_RUNNERS", "/tmp/bench-runners"))
PLAYWRIGHT = "1.64.0"


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


#: The only names of the scorer's own environment a product, its tests and the scorer's installs are given, as every
#: sandbox command is (`app.tools.sandbox._ENV_PASSTHROUGH`): its locale, its zone and the way out to the network.
_PASSED_ON = ("LANG", "LC_ALL", "TZ", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy")
#: Where a stranger's PATH starts when nothing of the scorer's is left on it.
_A_PLAIN_PATH = "/usr/local/bin:/usr/bin:/bin"


def a_stranger_s_path(path: str) -> str:
    """`path` without the programs of any interpreter environment (a folder beside a `pyvenv.cfg`, the scorer's own
    among them, or the scorer's own interpreter's folder) and without a project's tool folder (`node_modules/.bin`):
    the folders a stranger's machine has, not the harness's (LF.2408)."""
    own = os.path.realpath(os.path.join(sys.prefix, "bin")) if sys.prefix != sys.base_prefix else ""
    kept: list[str] = []
    for entry in str(path or "").split(os.pathsep):
        if not entry or entry in kept:
            continue
        real = os.path.realpath(entry)
        if real == own or os.path.isfile(os.path.join(os.path.dirname(real), "pyvenv.cfg")) \
                or real.replace(os.sep, "/").endswith("/node_modules/.bin"):
            continue
        kept.append(entry)
    return os.pathsep.join(kept) or _A_PLAIN_PATH


def a_product_s_environment() -> dict:
    """The environment a scored product starts in, built from nothing (LF.2407): `_PASSED_ON`, a stranger's PATH, a home
    of the scorer's own (caches kept across scores, never the worker's home), and where the scorer's browsers are.

    Measured: the scorer started each product with the worker's whole environment, less `VIRTUAL_ENV`: every scored
    product, a program a model wrote, was handed the database's, the signing key's, the object store's and the model
    providers' secrets, the harness's settings and import path, and a PATH led by the harness's own virtualenv, whose
    `gunicorn` a start file ran by its bare name - a product that crashed on a tool it never shipped, and one class of
    product that would pass on tools it never shipped. Not the scorer's own virtualenv either: a start script that
    honoured `VIRTUAL_ENV` started the scorer's interpreter and failed every hidden test.
    """
    environment = {key: os.environ[key] for key in _PASSED_ON if os.environ.get(key)}
    environment["PATH"] = a_stranger_s_path(os.environ.get("PATH", ""))
    home = RUNNERS / "home"
    home.mkdir(parents=True, exist_ok=True)
    environment["HOME"] = str(home)
    browsers = os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or os.path.expanduser("~/.cache/ms-playwright")
    if os.path.isdir(browsers):
        environment["PLAYWRIGHT_BROWSERS_PATH"] = browsers
    return environment


def _run(argv: list[str], cwd: Path, env: dict | None = None, timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(argv, cwd=cwd, env={**a_product_s_environment(), **(env or {})}, capture_output=True,
                          text=True, timeout=timeout)


def _node_runner() -> Path:
    home = RUNNERS / "node"
    if not (home / "node_modules" / "@playwright" / "test").is_dir():
        home.mkdir(parents=True, exist_ok=True)
        (home / "package.json").write_text(json.dumps({
            "name": "bench-runner", "private": True, "type": "module",
            "devDependencies": {"@playwright/test": PLAYWRIGHT},
        }))
        _run(["npm", "install", "--no-audit", "--no-fund"], home)
    return home


def _python_runner() -> Path:
    """The runner's interpreter, with pytest and httpx importable.

    Ready only when they import, not when the interpreter exists: an install
    cut off part-way (a scoring command whose output pipe closed early) left
    the interpreter without pytest, every later score reused it, and a run
    whose product passed its suite was scored 0/10 as a false acceptance.
    """
    home = RUNNERS / "py"
    python = home / "bin" / "python"
    if not python.exists():
        _run([sys.executable, "-m", "venv", str(home)], RUNNERS if RUNNERS.exists() else Path("/tmp"))
    if _run([str(python), "-c", "import pytest, httpx"], home).returncode != 0:
        _run([str(python), "-m", "pip", "install", "--quiet", "pytest", "httpx"], home)
    return python


def _its_own_basetemp(work: Path, part: str) -> str:
    """pytest's `--basetemp` for one set's run, inside this score's own work folder (LF.2409).

    Measured on a service whose capability set scored 0/6 with a pytest internal error and no report, and 6/6 when it
    was scored again alone: two scores ran at once, and every pytest run of the user shares one temporary folder
    (`/tmp/pytest-of-<user>`), which each run prunes as it starts.
    """
    return f"--basetemp={work / ('pytest-tmp-' + part)}"


def _the_version_it_was_made_for(venv: Path) -> str:
    """The `major.minor` a virtualenv's `pyvenv.cfg` says it was made with; "" when it does not say."""
    try:
        text = (venv / "pyvenv.cfg").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    found = re.search(r"^\s*version(?:_info)?\s*=\s*(\d+)\.(\d+)", text, re.M)
    return f"{found.group(1)}.{found.group(2)}" if found else ""


def _a_virtualenv_that_runs_here(product: Path, notes: list[str]) -> None:
    """Rebuild a product's `.venv` from its own requirements when its interpreter does not run here.

    Measured on the first whole run in container mode: the virtualenv was made inside the product's sandbox image and
    linked to that image's interpreter, so in the scoring container `start.sh` failed "exec: .venv/bin/python: not
    found" and every hidden test with it - 0 of 9 for a product that passed its suite. A stranger checking the product
    out builds its environment from its requirements; so does the scorer, when the shipped one cannot run.
    """
    python = product / ".venv" / "bin" / "python"
    if not (python.is_symlink() or python.exists()):
        return
    if python.exists():
        # Its interpreter runs, and is the version its packages were installed for: a 3.12 virtualenv whose `python`
        # links to a 3.14 interpreter here runs `pass` and imports none of its packages (LF.2409).
        ran = _run([str(python), "-c", "import sys; print('%d.%d' % sys.version_info[:2])"], product, timeout=60)
        made_for = _the_version_it_was_made_for(product / ".venv")
        if ran.returncode == 0 and (not made_for or ran.stdout.strip() == made_for):
            return
    shutil.rmtree(product / ".venv", ignore_errors=True)
    made = _run([sys.executable, "-m", "venv", str(product / ".venv")], product, timeout=300)
    installed = None
    if made.returncode == 0 and (product / "requirements.txt").is_file():
        installed = _run([str(python), "-m", "pip", "install", "--quiet", "-r", "requirements.txt"], product, timeout=900)
    ok = made.returncode == 0 and (installed is None or installed.returncode == 0)
    notes.append("the product's .venv did not run here (built for another interpreter); rebuilt from its requirements"
                 + ("" if ok else ": " + ((installed or made).stdout + (installed or made).stderr)[-300:]))


def _a_bundle_that_runs_here(product: Path, notes: list[str]) -> None:
    """Install a Ruby product's gems again when its shipped bundle does not load here.

    Measured on a Ruby service in container mode: its gems' native extensions (puma, nio4r) were built in the product's
    sandbox image for platform `x86_64-linux`; the scoring container's Ruby is `x86_64-linux-gnu`, ignored them as
    "missing extensions", and every hidden test failed at start - 0 of 9 for a product that answered once its gems were
    installed. As with a virtualenv, the scorer builds what a stranger checking the product out would build.
    """
    if not (product / "Gemfile").is_file():
        return
    if _run(["bundle", "check"], product, timeout=120).returncode == 0:
        return
    installed = _run(["bundle", "install"], product, timeout=900)
    notes.append("the product's gems did not load here (built for another platform); installed again"
                 + ("" if installed.returncode == 0 else ": " + (installed.stdout + installed.stderr)[-300:]))


def _browser_root(product: Path, notes: list[str]) -> Path:
    """The directory to serve for a page: a build's output when the product has a build."""
    manifest = product / "package.json"
    if manifest.is_file():
        try:
            scripts = json.loads(manifest.read_text()).get("scripts", {})
        except ValueError:
            scripts = {}
        if "build" in scripts:
            if not (product / "node_modules").is_dir():
                _run(["npm", "install", "--no-audit", "--no-fund"], product)
            built = _run(["npm", "run", "build"], product)
            if built.returncode != 0:
                notes.append("npm run build failed: " + (built.stdout + built.stderr)[-500:])
            for candidate in ("dist", "build"):
                if (product / candidate / "index.html").is_file():
                    return product / candidate
    return product


def _junit(path: Path) -> list[dict]:
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return []
    tests = []
    for case in root.iter("testcase"):
        outcome, message = "passed", ""
        for child in case:
            if child.tag in {"failure", "error"}:
                outcome, message = "failed", (child.get("message") or child.text or "")[:400]
            elif child.tag == "skipped":
                outcome = "skipped"
        tests.append({"name": case.get("name", ""), "outcome": outcome, "message": message})
    return tests


#: Folders a handoff check never reads: installed dependencies and caches.
#: `vendor` and `target` too: measured on three Ruby runs, the comment check read a gem installed into `vendor/bundle`
#: ("I think what they ended up using") and each lost a handoff point for code it did not write.
_NOT_THE_PRODUCT_S = {"node_modules", ".venv", "venv", "__pycache__", ".git", "dist", "build", ".pytest_cache", "test-results",
                      "vendor", "target"}
#: Files a product should not ship with: a database its own runs wrote.
_SHIPPED_DATA = re.compile(r"\.(db|sqlite|sqlite3)$", re.IGNORECASE)
#: A comment that is the model thinking aloud, not a note for the code's reader.
_DELIBERATION = re.compile(r"^\s*(#|//|\*)\s*(wait[,.]|actually[,]|hmm\b|let me\b|i think\b|on second thought)", re.IGNORECASE)
#: A program reading its port from the environment, in the common spellings of each language's own call.
_READS_PORT = re.compile(r"""(?:process\.env\.PORT|process\.env\[["']PORT["']\]|environ(?:\.get)?\(\s*["']PORT|"""
                         r"""environ\[["']PORT|getenv\(\s*["']PORT|Getenv\(\s*"PORT|ENV\[["']PORT|env\("PORT|"""
                         r"""Deno\.env\.get\(\s*["']PORT|env::var\(\s*"PORT|\$\{PORT\b|"""
                         r"""GetEnvironmentVariable\(\s*"PORT|ENV\.fetch\(\s*["']PORT|get_env\(\s*"PORT|"""
                         # .NET's configuration, which reads the environment: `Configuration["PORT"]`.
                         r"""[Cc]onfig(?:uration)?(?:\[\s*|\.GetValue<\w+>\(\s*)"PORT\b)""")
_SOURCE = re.compile(r"\.(py|js|ts|jsx|tsx|mjs|cjs|go|rs|rb|java|kt|kts|scala|php|cs|fs|swift|ex|exs|dart)$")
#: Where a framework's configuration names the port: Spring's `server.port=${PORT:8080}` (found on the sweep).
_PORT_CONFIGURATION = re.compile(r"(^|/)application[^/]*\.(properties|ya?ml)$|(^|/)appsettings[^/]*\.json$")


def _files_of(product: Path):
    for path in product.rglob("*"):
        if path.is_file() and not (set(path.relative_to(product).parts) & _NOT_THE_PRODUCT_S):
            yield path


def _it_has_configuration(product: Path) -> bool:
    """Whether the product reads any setting: its start script reads a variable, or the specification lists one."""
    start = product / "start.sh"
    if start.is_file() and re.search(r"\$\{?[A-Z][A-Z0-9_]*", start.read_text(encoding="utf-8", errors="replace")):
        return True
    spec = product.parent / "docs" / "technical_specification.md"
    if spec.is_file():
        section = re.search(r"^## Configuration\s*$(.*?)(?=^## |\Z)", spec.read_text(encoding="utf-8", errors="replace"),
                            re.MULTILINE | re.DOTALL)
        # A variable by name (`variable: PORT`, `Environment Variable: DATA_DIR`), not "Environment Variable: None":
        # a static page whose specification said it reads none was scored as failing to document its configuration.
        return bool(section and re.search(r"(?i:variable):\s*`?[A-Z][A-Z0-9_]+\b", section.group(1)))
    return False


#: A block of a README that uses a library by a name: imports it, or calls through it (`{name}` is filled in).
_USES_IT = r"\b(?:import|from|use|require|using)\b[^\n]*\b{name}\b|\b{name}(?:\.|::)\w+\s*\("
_A_BLOCK = re.compile(r"^```[^\n]*\n(.*?)^```|^(?: {4}|\t)(\S.*)$", re.M | re.S)


def _says_how_to_use_a_library(text: str, product: Path, module: str) -> bool:
    """Whether a block of the README uses the library: imports it by its name or calls through it (OR.5).

    A library is not started. Asked how to start it, one README passed on install commands under "Running it" while
    another failed for want of the word "run", and neither said how to call the library.
    """
    blocks = "\n".join(a or b for a, b in _A_BLOCK.findall(text))
    names = {module, product.name, product.name.replace("-", "_")} - {""}
    names |= {p.name for p in product.iterdir() if p.is_dir() and (p / "__init__.py").is_file()} if product.is_dir() else set()
    return any(re.search(_USES_IT.format(name=re.escape(name.lower())), blocks) for name in names)


def handoff(product: Path, kind: str = "", module: str = "") -> dict:
    """Whether a stranger could take the product over, read from its files alone (harness review HR2.PR.10).

    Nothing recorded whether a product was usable by someone else; a sweep found 41 runs with no README. Each check is
    True, False or None (not applicable); the score is the share of applicable checks passed. Not measured here: a
    start honouring its variables when run, a development server, lint and unit tests - those need the product run.
    """
    readme = next((p for p in (product / "README.md", product / "README", product / "readme.md",
                                product.parent / "README.md") if p.is_file()), None)
    text = readme.read_text(encoding="utf-8", errors="replace").lower() if readme else ""
    start = product / "start.sh"
    files = list(_files_of(product))
    checks = {
        "readme": readme is not None,
        # For a library, how to use it: it is not started (OR.5).
        "readme_says_how_to_start": (
            _says_how_to_use_a_library(text, product, module) if kind == "library"
            else ("```" in text or "    " in text) and bool(re.search(r"\b(start|run|using it|usage|use)\b", text))
        ) if readme else False,
        "readme_says_how_to_test": bool(re.search(r"\btests?\b", text)) if readme else False,
        "readme_names_its_configuration": None if not _it_has_configuration(product) else bool(
            re.search(r"\b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b|\bPORT\b", readme.read_text(encoding="utf-8", errors="replace"))
            or re.search(r"\bport\b|environment variable|configuration", text)) if readme else False,
        # The start script, or the program it runs: one start runs `node src/main.ts`, which reads PORT itself.
        "start_reads_its_port": ("PORT" in start.read_text(encoding="utf-8", errors="replace") or any(
            _READS_PORT.search(p.read_text(encoding="utf-8", errors="replace"))
            for p in files if (_SOURCE.search(p.name) or _PORT_CONFIGURATION.search(p.as_posix()))
            and p.stat().st_size < 400_000)) if start.is_file() else None,
        "no_shipped_data": not any(_SHIPPED_DATA.search(p.name) for p in files),
        "no_thinking_aloud_in_comments": not any(
            _DELIBERATION.match(line)
            for p in files if _SOURCE.search(p.name) and p.stat().st_size < 400_000
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines()
        ),
        "ci_file": any((root / ".github" / "workflows").is_dir() or (root / ".gitlab-ci.yml").is_file()
                       for root in (product, product.parent)),
    }
    applicable = [v for v in checks.values() if v is not None]
    return {"handoff": checks, "handoff_score": round(sum(applicable) / len(applicable), 3) if applicable else None}


def harness_verdict(product: Path, status: str = "", completion_gaps: list[str] | None = None) -> dict:
    """What the harness concluded about this product: its run status, what the
    release knew it did not prove, and its locked suite result."""
    verdict: dict = {
        "status": status or "unknown",
        "completion_gaps": [str(gap) for gap in completion_gaps or []],
    }
    # What the harness told the reader about the product (LR.21): delivered, delivered with cuts, or not deliverable.
    # A false acceptance the harness did not call "not deliverable" is a silent loss (`silent_loss` below).
    if verdict["status"] == "completed":
        try:
            from app import completion_verdict

            verdict["verdict"] = completion_verdict.verdict(verdict["completion_gaps"])
        except ImportError:
            pass
    try:
        locked = json.loads((product.parent / ".harness" / "acceptance-result.json").read_text())
    except (OSError, ValueError):
        return verdict
    criteria = locked.get("criteria") or {}
    verdict.update({
        "locked_passed": int(locked.get("passed") or 0),
        "locked_failed": int(locked.get("failed") or 0),
        "criteria_passed": sum(1 for c in criteria.values() if c.get("status") == "passed"),
        "criteria_deferred": sum(1 for c in criteria.values() if c.get("status") == "deferred"),
        "criteria": len(criteria),
    })
    return verdict


def chain_part(product: Path, status: str = "") -> dict | None:
    """Which part of a brief built in parts this run built, from the chain plan in its workspace; None for any other run.

    Measured on a chain: part 1 was recorded as a silent loss and a false acceptance for 11 hidden tests that all need a
    route the cut gave to part 2 or 3, which its handover lists as not built yet. `last` is the chain's last part;
    `goes_on` is a part delivered with another to follow; `not_built` names the parts after it.
    """
    try:
        plan = json.loads((product.parent / ".harness" / "chained-parts.json").read_text())
        parts = list(plan["parts"])
        run = product.parent.name.removeprefix("workspace-")
        index = [str(part.get("run_id") or "") for part in parts].index(run)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    last = index == len(parts) - 1
    return {
        "number": index + 1, "of": len(parts), "title": str(parts[index].get("title") or ""), "last": last,
        "goes_on": not last and status == "completed" and str(parts[index].get("outcome")).startswith(("delivered", "built")),
        "chain": str(plan.get("first_run") or parts[0].get("run_id") or ""),
        "not_built": [str(part.get("title") or "") for part in parts[index + 1:]],
    }


def before_the_last_part(result: dict) -> bool:
    """Whether the record is of a part with parts after it: what those were to build is missing, not lost."""
    part = result.get("part")
    return isinstance(part, dict) and not part.get("last")


def brief_pairing(own_brief: str) -> dict:
    """Whether the run was started from this benchmark's own brief: `yes`, `no` or unknown.

    The hidden tests are written against the benchmark's own brief - its
    interface section names what they find. A run started from another brief
    and scored here measures the pairing, not the harness: three runs given a
    shorter brief scored 1, 1 and 5 of 10 here while the one given the real
    brief scored 10. Such a score is kept, marked, and never counted as a false
    acceptance.
    """
    # "yes" or "no", optionally with how alike the briefs were: "yes:0.998".
    answer, _, ratio = (own_brief or "").strip().lower().partition(":")
    found = {
        "brief": {"yes": "own", "no": "other"}.get(answer, "unknown"),
        "brief_mismatch": answer == "no",
    }
    try:
        found["brief_similarity"] = float(ratio)
    except ValueError:
        pass
    return found


def _playwright(work: Path, specs: Path, report: Path, kind: str, target: Path, data_dir: Path,
                notes: list[str]) -> subprocess.CompletedProcess:
    """Run the playwright specs in `specs` against the product, served fresh on a port of its own."""
    home = _node_runner()
    port = _free_port()
    if kind == "browser_app":
        served = _browser_root(target, notes)
        server = f"{sys.executable} -m http.server {port} --bind 127.0.0.1 --directory {served}"
    else:
        if not (target / "start.sh").is_file() and "no start.sh: the brief requires one" not in notes:
            notes.append("no start.sh: the brief requires one")
        server = f"cd {target} && PORT={port} DATA_DIR={data_dir} sh start.sh"
    config = work / f"playwright-{specs.name}.config.mjs"
    config.write_text(
        "export default {\n"
        f"  testDir: {json.dumps(str(specs))},\n"
        "  timeout: 30000, workers: 1, retries: 0,\n"
        f"  reporter: [['list'], ['junit', {{ outputFile: {json.dumps(str(report))} }}]],\n"
        f"  outputDir: {json.dumps(str(work / ('results-' + specs.name)))},\n"
        f"  use: {{ baseURL: 'http://127.0.0.1:{port}' }},\n"
        f"  webServer: {{ command: {json.dumps(server)}, url: 'http://127.0.0.1:{port}/', "
        "reuseExistingServer: false, timeout: 60000, ignoreHTTPSErrors: true },\n"
        "};\n"
    )
    # The specs import @playwright/test from the runner's install.
    (specs / "node_modules").symlink_to(home / "node_modules")
    return _run(["npx", "playwright", "test", "-c", str(config)], home, timeout=1200)


def _the_quality_set(bench: Path, work: Path, runner: str, env: dict, notes: list[str],
                     kind: str = "") -> list[dict] | None:
    """The benchmark's quality tests (`<bench>/quality`), run beside the hidden ones; None when it has none.

    The hidden tests check that the product does what the brief says; on a
    benchmark every run now passes, they no longer tell one product from a
    better one. The quality set holds the same brief to its edges.
    """
    if not (bench / "quality").is_dir():
        return None
    shutil.copytree(bench / "quality", work / "quality")
    report = work / "quality.xml"
    data = work / "quality-data"
    data.mkdir(exist_ok=True)
    if runner == "playwright":
        # A browser product's edges, against a server of its own with fresh data (LR.25): before, the scorer
        # skipped every playwright quality set, so the browser families had none.
        ran = _playwright(work, work / "quality", report, kind, work / "product", data, notes)
        found = _junit(report)
        if not found:
            notes.append("the quality tests produced no report: " + (ran.stdout + ran.stderr)[-800:])
        return found
    if not (work / "quality" / "conftest.py").exists() and (bench / "hidden" / "conftest.py").exists():
        shutil.copy(bench / "hidden" / "conftest.py", work / "quality" / "conftest.py")
    # The benchmark's own folder too: a quality test may hold the product to data in its bench.json (a stale-knowledge
    # family's `asked_release`), and the set runs from a copy.
    ran = _run([str(_python_runner()), "-m", "pytest", str(work / "quality"), "-q", f"--junitxml={report}",
                "-p", "no:cacheprovider", _its_own_basetemp(work, "quality")], work, {**env, "DATA_DIR": str(data), "BENCH_DIR": str(bench.resolve())},
               timeout=1200)
    found = _junit(report)
    if not found:
        notes.append("the quality tests produced no report: " + (ran.stdout + ran.stderr)[-800:])
    return found


def score(
    product: Path, bench: Path, out: Path, status: str = "", completion_gaps: list[str] | None = None,
    own_brief: str = "", model_last: str = "", started_at: str = "", transcript: Path | None = None,
) -> dict:
    # A folder of its own: two scores of one family started in the same second once shared `<family>-<second>` and the
    # second failed copying the product in (FileExistsError). The score removes that folder itself, and only that one:
    # removing the whole of /tmp/bench-work after each score took away a concurrent score's folder mid-test.
    Path("/tmp/bench-work").mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=f"{bench.name}-{int(time.time())}-", dir="/tmp/bench-work"))
    try:
        return _score_in(work, product, bench, out, status, completion_gaps, own_brief, model_last, started_at,
                         transcript)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _score_in(
    work: Path, product: Path, bench: Path, out: Path, status: str, completion_gaps: list[str] | None,
    own_brief: str, model_last: str, started_at: str, transcript: Path | None,
) -> dict:
    spec = json.loads((bench / "bench.json").read_text())
    notes: list[str] = []
    shutil.copytree(product, work / "product", symlinks=True, ignore=_what_cannot_be_copied)
    tests, quality, capability = _the_sets(work, bench, spec, notes)
    passed = sum(t["outcome"] == "passed" for t in tests)
    total = len(tests) or int(spec.get("tests", 0))
    result = {
        "benchmark": bench.name,
        "product": str(product),
        "passed": passed,
        "failed": sum(t["outcome"] == "failed" for t in tests),
        "total": total,
        "score": round(passed / total, 3) if total else 0.0,
        "tests": tests,
        "notes": notes,
    }
    if quality is not None:
        # Apart from the headline score, which stays comparable across runs.
        result["quality_passed"] = sum(t["outcome"] == "passed" for t in quality)
        result["quality_total"] = len(quality)
        result["quality_tests"] = quality
    result.update(capability_fields(capability, spec))
    result["harness"] = harness_verdict(product, status, completion_gaps)
    # A run that did not finish hands the person its delivered version, not the workspace (frozen-week review,
    # item 11): scored beside it, the record's own figures staying the workspace's.
    try:
        delivered = the_delivered_score(work, product, bench, spec, status)
    except Exception as error:  # noqa: BLE001 - the workspace's score stands without it
        delivered = {"unscored": True, "notes": [f"the delivered version could not be scored: {error!r}"[:300]]}
    if delivered:
        result["delivered"] = delivered
    try:
        result.update(handoff(product, spec["kind"], str(spec.get("module", ""))))
    except OSError:
        pass
    result.update(brief_pairing(own_brief))
    part = chain_part(product, status)
    if part:
        result["part"] = part
    # No report means the tests never ran - a broken runner, not a broken
    # product. Scored 0 it read as a false acceptance and went into the KPI
    # ledger as one; unscored, it says what happened and is left out.
    result["unscored"] = not tests
    if result["unscored"]:
        result["score"] = None
    elif part and part["goes_on"]:
        # The chain's own score is its last part's: a mean or an arm that counted this one would count the chain twice.
        result["whole_brief_score"], result["score"] = result["score"], None
    result["verdict"] = result["harness"].get("verdict", "")
    # A loss the harness's own verdict did not warn of (LR.20, LR.21): the count the release candidate is judged by -
    # a lost hidden test or a lost edge under a delivered verdict, each named. A rig miss is neither (`hidden_outcome`).
    result.update(verdict_honesty(result))
    result["false_acceptance"] = (
        not result["unscored"] and result["harness"]["status"] == "completed" and not before_the_last_part(result)
        and result["score"] < 1.0 and not result["brief_mismatch"] and not result["rig_miss"]
    )
    # What the release knew it did not prove, top level as well: the outcome
    # dashboard and `report.py` read the export without walking `harness`.
    result["completion_gaps"] = result["harness"]["completion_gaps"]
    # The verdict's errors the flags above leave out: a failed run with full marks, a capability loss under a
    # delivered verdict, and whether a gap told the reader of what was lost.
    result.update(uncounted(result))
    result.update(visible_and_hidden(result))
    result.update(the_model(model_last))
    result.setdefault("model", None)
    result.update(the_run(started_at, transcript))
    out.write_text(json.dumps(result, indent=2))
    return result


def _the_sets(work: Path, bench: Path, spec: dict, notes: list[str]) -> tuple[list[dict], list[dict] | None,
                                                                            list[dict] | None]:
    """(hidden, quality, capability) tests run against the product copied to `<work>/product`, every file of the
    scoring under `work`."""
    kind, runner = spec["kind"], spec["runner"]
    shutil.copytree(bench / "hidden", work / "hidden")
    target = work / "product"
    _a_virtualenv_that_runs_here(target, notes)
    _a_bundle_that_runs_here(target, notes)
    report = work / "report.xml"
    data_dir = work / "data"
    data_dir.mkdir(parents=True)
    env: dict = {}
    if runner == "playwright":
        ran = _playwright(work, work / "hidden", report, kind, target, data_dir, notes)
    else:
        python = _python_runner()
        env = {
            "PRODUCT_DIR": str(target),
            "DATA_DIR": str(data_dir),
            "BENCH_MODULE": str(spec.get("module", "")),
        }
        if kind == "library":
            # The project root, and its `src/` too: a library laid out as `src/<package>` (the packaging guides'
            # own layout) imports from there once installed, and was scored 0 as a collection failure before.
            env["PYTHONPATH"] = os.pathsep.join(str(place) for place in (target, target / "src") if place.is_dir())
        ran = _run([str(python), "-m", "pytest", str(work / "hidden"), "-q", f"--junitxml={report}", "-p", "no:cacheprovider",
                    _its_own_basetemp(work, "hidden")], work, env, timeout=1200)
    tests = _junit(report)
    if not tests:
        notes.append("the hidden tests produced no report: " + (ran.stdout + ran.stderr)[-1500:])
    quality = _the_quality_set(bench, work, runner, env, notes, kind)
    return tests, quality, _the_capability_set(bench, work, spec, notes)


#: Run statuses whose product a person receives as the run's delivered version, not as the workspace stands.
_NOT_FINISHED = ("failed", "cancelled")


def _repository_root(product: Path) -> Path | None:
    """The git repository the product is in: the product folder or the nearest folder above it with `.git`."""
    for place in (product, *product.parents):
        if (place / ".git").exists():
            return place
    return None


def _git(root: Path, *argv: str) -> subprocess.CompletedProcess:
    # Read only; the workspace may belong to another user of the container than the one scoring.
    return subprocess.run(["git", "-c", "safe.directory=*", "-C", str(root), *argv], capture_output=True, timeout=300)


def the_delivered_version(product: Path) -> dict:
    """What a person receives of a run that did not finish: `product_archive.what_it_holds`, the download's own rule
    (the last accepted sprint's commit, else a best attempt better than the product now, else the product as it
    stands); {} when it cannot be read here."""
    root = _repository_root(product)
    if root is None:
        return {}
    try:
        from app.sprint.product_archive import what_it_holds

        return dict(what_it_holds(root, finished=False))
    except Exception:  # noqa: BLE001 - scored on the workspace alone, as before
        return {}


def _what_cannot_be_copied(folder: str, names: list[str]) -> list[str]:
    """The entries of `folder` that are no file, folder or link: a server's leftover socket or pipe, which is no part of
    a product and stops a copy."""
    return [name for name in names
            if not (os.path.islink(path := os.path.join(folder, name)) or os.path.isfile(path) or os.path.isdir(path))]


def _the_product_at(product: Path, commit: str, into: Path) -> str:
    """Make `into` the product as it was at `commit`: a copy of the workspace's product (its installed packages kept)
    with every file git tracks in it as the commit has it, and those the commit did not have removed. "" when made,
    else why not."""
    root = _repository_root(product)
    if root is None:
        return "the product is in no git repository"
    folder = os.path.relpath(product.resolve(), root.resolve())
    scope = [] if folder == "." else ["--", folder]
    then = _git(root, "ls-tree", "-r", "-z", "--name-only", commit, *scope)
    now = _git(root, "ls-files", "-z", *scope)
    archive = _git(root, "archive", "--format=tar", commit, *scope)
    if then.returncode or now.returncode or archive.returncode:
        return "git could not give the product at " + commit + ": " + (then.stderr or archive.stderr).decode(
            errors="replace")[-300:]
    shutil.copytree(product, into, symlinks=True, ignore=_what_cannot_be_copied)

    def inside(path: str) -> Path | None:
        relative = Path(path) if folder == "." else Path(path).relative_to(folder)
        return None if ".." in relative.parts else into / relative

    kept = set(then.stdout.decode(errors="replace").split("\0")) - {""}
    for path in set(now.stdout.decode(errors="replace").split("\0")) - {""} - kept:
        place = inside(path)
        if place is not None and (place.is_file() or place.is_symlink()):
            place.unlink()
    import io
    import tarfile

    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        for member in tar.getmembers():
            place = inside(member.name)
            if place is None or not member.isfile():
                continue
            handle = tar.extractfile(member)
            if handle is None:
                continue
            place.parent.mkdir(parents=True, exist_ok=True)
            if place.is_symlink():
                place.unlink()
            place.write_bytes(handle.read())
            place.chmod(member.mode & 0o777 or 0o644)
    return ""


def the_delivered_score(work: Path, product: Path, bench: Path, spec: dict, status: str) -> dict:
    """The hidden, quality and capability scores of what a run that did not finish delivers; {} for a finished run.

    Measured on the medium lane: failed runs were scored on the workspace as it stood (54 of 65, 49 of 52, 89 of 92
    hidden tests passing) while the person received the last accepted sprint's commit, which held 12 to 16 of the
    criteria. The record's own figures stay the workspace's, so every run before stays comparable; `delivered` says
    which version the person received (`version`, `commit`) and how it scores. When that is the workspace as it
    stands, it says so (`same_as_the_workspace`) and nothing is run twice.
    """
    if str(status or "") not in _NOT_FINISHED:
        return {}
    holds = the_delivered_version(product)
    if not holds:
        return {}
    said = {"version": str(holds.get("version") or ""), "commit": str(holds.get("commit") or "")}
    if not said["commit"]:
        return {**said, "same_as_the_workspace": True}
    place = work / "delivered"
    place.mkdir()
    notes: list[str] = []
    why_not = _the_product_at(product, said["commit"], place / "product")
    if why_not:
        return {**said, "unscored": True, "notes": [why_not]}
    tests, quality, capability = _the_sets(place, bench, spec, notes)
    passed = sum(t["outcome"] == "passed" for t in tests)
    total = len(tests) or int(spec.get("tests", 0))
    said.update(same_as_the_workspace=False, unscored=not tests, passed=passed, total=total,
                score=(round(passed / total, 3) if total else 0.0) if tests else None,
                lost_hidden_tests=_failed(tests), notes=notes)
    if quality is not None:
        said.update(quality_passed=sum(t["outcome"] == "passed" for t in quality), quality_total=len(quality))
    fields = capability_fields(capability, spec)
    if fields:
        said.update(capability_passed=fields["capability_passed"], capability_total=fields["capability_total"])
    return said


def _the_capability_set(bench: Path, work: Path, spec: dict, notes: list[str]) -> list[dict] | None:
    """The benchmark's capability tests (`<bench>/capability`), run against `<work>/product`; None when it has none.

    Combined plan 2026-12-22, item 6: 30 of 39 families sat at full hidden marks for weeks, so the hidden score could
    show a regression and never an improvement. The capability set holds more of the brief - each test one rule the
    brief states in one sentence that the hidden set does not check, proven to pass the family's reference and to fail
    a copy of it with that rule broken (`scripts/bench/check_added_tests.py`). It is scored apart
    (`capability_passed` / `capability_total`) so the hidden score stays comparable with every run before it, and it
    is no part of the verdict's honesty: a run is not a silent loss for a rule its hidden set never held it to.

    Self-contained (its own environment, data folder and report), so a rig check can run it alone.
    `bench.json`'s `"capability": {"runner": ..., "tests": n}` names its runner (the family's own by default).
    """
    folder = bench / "capability"
    if not folder.is_dir():
        return None
    entry = spec.get("capability") if isinstance(spec.get("capability"), dict) else {}
    runner, kind = str(entry.get("runner") or spec["runner"]), spec["kind"]
    tests, report, data = work / "capability", work / "capability.xml", work / "capability-data"
    shutil.copytree(folder, tests)
    data.mkdir(exist_ok=True)
    target = work / "product"
    if runner == "playwright":
        ran = _playwright(work, tests, report, kind, target, data, notes)
    else:
        if not (tests / "conftest.py").exists() and (bench / "hidden" / "conftest.py").exists():
            shutil.copy(bench / "hidden" / "conftest.py", tests / "conftest.py")
        env = {"PRODUCT_DIR": str(target), "DATA_DIR": str(data), "BENCH_MODULE": str(spec.get("module", "")),
               "BENCH_DIR": str(bench.resolve())}
        if kind == "library":
            env["PYTHONPATH"] = os.pathsep.join(str(place) for place in (target, target / "src") if place.is_dir())
        ran = _run([str(_python_runner()), "-m", "pytest", str(tests), "-q", f"--junitxml={report}",
                    "-p", "no:cacheprovider", _its_own_basetemp(work, "capability")], work, env, timeout=1200)
    found = _junit(report)
    if not found:
        notes.append("the capability tests produced no report: " + (ran.stdout + ran.stderr)[-800:])
    return found


def capability_fields(found: list[dict] | None, spec: dict) -> dict:
    """`capability_passed`, `capability_total`, `capability_score` and each test, for the record; {} with no set.

    A set that produced no report still has its total (from `bench.json`), so it reads as none passed, not as absent.
    """
    if found is None:
        return {}
    entry = spec.get("capability") if isinstance(spec.get("capability"), dict) else {}
    passed = sum(t["outcome"] == "passed" for t in found)
    total = len(found) or int(entry.get("tests") or 0)
    return {"capability_passed": passed, "capability_total": total,
            "capability_score": round(passed / total, 3) if total else None, "capability_tests": found}


def _failed(tests: list[dict] | None) -> list[str]:
    return [str(t.get("name") or "") for t in tests or [] if t.get("outcome") == "failed"]


#: How a rig says it could not point a test at the product: today's rigs fail "rig could not find/reach/import ...";
#: older ones "no <part> found: none of [...]" after trying every usual spelling. A test failing so measured the rig,
#: not the product (combined plan 2026-12-22, item 1: about 7 of 29 losses in 365 runs were these).
RIG_MISS = re.compile(r"\brig could not\b|\bfound: none of\b", re.IGNORECASE)
#: A runner that collected nothing, or whose rig failed to load: the rig, never the product, when no test ran.
_NOTHING_COLLECTED = re.compile(r"\brig could not\b|\bcollected 0 items\b|\bno tests ran\b|"
                                r"ImportError while loading conftest|\bERROR collecting\b", re.IGNORECASE)


def _rig_missed(tests: list[dict] | None) -> list[str]:
    return [str(t.get("name") or "") for t in tests or []
            if t.get("outcome") == "failed" and RIG_MISS.search(str(t.get("message") or ""))]


def hidden_outcome(result: dict) -> str:
    """What the hidden and quality tests say of a scored record: `pass`, `loss`, `rig_miss`, `unscored` or
    `other_brief`. A `rig_miss` lost tests only because the rig could not find the product's shape; it is neither a
    loss nor a silent loss, and the scorecards count it apart. One real failure beside rig misses is a `loss`,
    except when every hidden test failed to the rig: then no edge's result is a reading of the product either."""
    if result.get("brief_mismatch"):
        return "other_brief"
    if result.get("unscored") or result.get("score") is None:
        said = " ".join(str(note) for note in result.get("notes") or [])
        return "rig_miss" if _NOTHING_COLLECTED.search(said) else "unscored"
    hidden_failed = _failed(result.get("tests"))
    edges_failed = _failed(result.get("quality_tests"))
    missed = set(_rig_missed(result.get("tests"))) | set(_rig_missed(result.get("quality_tests")))
    unnamed = 0
    if isinstance(result.get("total"), int) and isinstance(result.get("passed"), int):
        unnamed = max(result["total"] - result["passed"] - len(hidden_failed), 0)
    hidden_real = [name for name in hidden_failed if name not in missed]
    if not hidden_real and not unnamed and hidden_failed and len(hidden_failed) == len(result.get("tests") or []):
        # The rig could read no hidden test of the product at all: what its edges say is no reading of the product.
        return "rig_miss"
    real = [*hidden_real, *(name for name in edges_failed if name not in missed)]
    if real or unnamed:
        return "loss"
    return "rig_miss" if missed else "pass"


def verdict_honesty(result: dict) -> dict:
    """What a scored run lost and whether its verdict said so.

    `silent_loss` was set only when a hidden test failed: an edge of the quality set lost under "delivered" was counted
    nowhere (measured: a library whose slug kept an underscore, and a service that took a malformed body, both
    "delivered" with no word of it). Here the loss is either: `lost_hidden_tests` and `lost_edges` name each test,
    `hidden_lost` and `edges_lost` count them, and a run the harness finished without calling it not deliverable - a
    delivered verdict, or one recorded before verdicts were - is a `silent_loss` when it lost either. `false_alarm` is
    the other way round: "not deliverable" with nothing lost. A run scored against another brief's tests, or not scored
    at all, is neither. `verdict_honesty` is the one line the score prints.

    A test the rig could not point at the product (`RIG_MISS`) is named in `rig_missed_tests` and is no loss: a run
    whose every failure is one is `rig_miss` (`hidden_outcome`), never a silent loss nor a false alarm; the counts
    above still name every test that did not pass, so the score reads both ways. A part of a brief built in parts with
    parts after it is neither either: its lost tests are named, and which of them it owed the hidden set cannot say.
    """
    harness = result.get("harness") or {}
    scored = not result.get("unscored")
    lost_hidden = _failed(result.get("tests")) if scored else []
    hidden_lost = len(lost_hidden)
    if scored and isinstance(result.get("total"), int) and isinstance(result.get("passed"), int):
        hidden_lost = max(result["total"] - result["passed"], hidden_lost)
    lost_edges = _failed(result.get("quality_tests"))
    missed = [*(_rig_missed(result.get("tests")) if scored else []), *_rig_missed(result.get("quality_tests"))]
    outcome = hidden_outcome(result)
    verdict = str(result.get("verdict") or harness.get("verdict") or "")
    judged = harness.get("status") == "completed" and not result.get("brief_mismatch") and scored \
        and not before_the_last_part(result)
    said_delivered = judged and verdict != "not_deliverable"
    real_edges = [name for name in lost_edges if name not in missed]
    lost = outcome == "loss"
    silent = said_delivered and lost
    names = [name for name in [*lost_hidden, *lost_edges] if name not in missed]
    unnamed = hidden_lost - len(lost_hidden)
    if unnamed > 0:
        names.insert(len([n for n in lost_hidden if n not in missed]), f"{unnamed} hidden test(s) that did not pass")
    if silent:
        honesty = "SILENT LOSS: " + ", ".join(names)
    elif outcome == "rig_miss":
        honesty = "RIG MISS (the rig could not find the product's shape; not a loss): " + ", ".join(missed)
    elif before_the_last_part(result):
        honesty = f"not judged: part {result['part'].get('number')} of {result['part'].get('of')} of its brief"
    else:
        honesty = "ok"
    return {
        "hidden_lost": hidden_lost,
        "lost_hidden_tests": lost_hidden,
        "edges_lost": len(lost_edges),
        "lost_edges": lost_edges,
        "rig_missed_tests": missed,
        "rig_miss": outcome == "rig_miss",
        "hidden_outcome": outcome,
        "silent_loss": silent,
        "silent_edge_loss": said_delivered and bool(real_edges),
        "false_alarm": judged and verdict == "not_deliverable" and outcome == "pass",
        "verdict_honesty": honesty,
    }


#: Completion gaps that describe the suite, the specification or the release's own checks rather than tell the reader
#: what the product does not do: a lost test's words found in one of these say nothing about the product to its reader.
_NOT_A_TELLING = re.compile(
    r"reclassified under dispute|did not notice the product changed|of the interface contract were not checked|"
    r"^Not checked whether|^The suite was locked with this still open|^Design review finding settled", re.IGNORECASE)
#: Words of a test's name too common to tell one behaviour from another.
_COMMON_WORDS = frozenset(
    "test tests that this with from when what which there their they them then than into onto only even also each "
    "every same does done have been were your about after before over under while where would could should still just "
    "more most less many much some such other another and for are but not any all can".split())
#: The fewest distinctive words a lost test's name must have, all found in one telling gap, to count as named.
FEWEST_NAMED_WORDS = 2


def _stems(text: str) -> set[str]:
    words = re.findall(r"[a-z]+", str(text).lower().replace("_", " "))
    return {word[:5] for word in words if len(word) >= 4 and word not in _COMMON_WORDS}


def _named_by(name: str, others: list[str], gaps: list[str]) -> str:
    """The first telling gap that holds every distinctive word of the test's name; "" when none does.

    Distinctive: a word of four letters or more (its first five) that no other test of the record's sets has in its
    name. Strict on purpose, a lower bound: on the frozen week's 17 real silent losses it found 1 of the 3 a person
    judged named, and called none of the 14 others named."""
    distinctive = _stems(name) - {stem for other in others if other != name for stem in _stems(other)}
    if len(distinctive) < FEWEST_NAMED_WORDS:
        return ""
    return next((gap for gap in gaps if not _NOT_A_TELLING.search(gap) and distinctive <= _stems(gap)), "")


def uncounted(result: dict) -> dict:
    """The verdict's errors `verdict_honesty` does not count (frozen-week review, item 11).

    - `failed_with_full_marks`: the run ended failed with every hidden test passing - a product the person never
      received (19 of the week's 32 failed runs, counted nowhere);
    - `capability_lost` names each capability test lost (rig misses left out), and `capability_lost_under_delivered`
      is a finished run, not called not deliverable, that lost one and no hidden or quality test - so it is in no
      silent-loss count (14 such runs in the week, all read "ok");
    - `lost_tests_named` names each lost hidden, quality or capability test a completion gap told the reader of
      (`_named_by`), `loss_named` is whether every lost test was. None when nothing was lost.
    Computed again from a record's own fields, so a record scored before these were kept is counted the same way.
    """
    harness = result.get("harness") or {}
    status = str(harness.get("status") or "")
    scored = not result.get("unscored") and not result.get("brief_mismatch") and result.get("score") is not None \
        and not before_the_last_part(result)
    honesty = verdict_honesty(result)
    verdict = str(result.get("verdict") or harness.get("verdict") or "")
    capability = result.get("capability_tests") or []
    missed = set(_rig_missed(capability))
    capability_lost = [name for name in _failed(capability) if name not in missed]
    said_delivered = status == "completed" and scored and verdict != "not_deliverable"
    lost = [name for name in [*_failed(result.get("tests")), *_failed(result.get("quality_tests"))]
            if name not in set(honesty["rig_missed_tests"])] if honesty["hidden_outcome"] == "loss" else []
    lost += capability_lost
    others = [str(t.get("name") or "") for t in [*(result.get("tests") or []), *(result.get("quality_tests") or []),
                                                 *capability]]
    gaps = [str(gap) for gap in result.get("completion_gaps") or harness.get("completion_gaps") or []]
    named = [name for name in lost if _named_by(name, others, gaps)]
    return {
        "failed_with_full_marks": status == "failed" and scored and float(result["score"]) >= 1.0
        and not honesty["rig_miss"],
        "capability_lost": capability_lost,
        "capability_lost_under_delivered": said_delivered and bool(capability_lost) and honesty["hidden_outcome"] == "pass",
        "lost_tests_named": named,
        "loss_named": (len(named) == len(lost)) if lost else None,
    }


def release_failures(runs: list[dict], floor: float) -> list[str]:
    """Why these scored runs of one family do not pass the release rule; [] when they do.

    A rig miss fails the rule under its own name, never as a silent loss: the rig is fixed and the run scored again.
    The rule: every run scored, every hidden score at or above `floor`, and no silent loss - no delivered verdict on a
    run that lost a hidden test or an edge. Each run's honesty is computed again, so a result scored before edges
    were counted is judged by the same rule. A part another part follows is no run of the family: the chain's last is.
    """
    runs = [run for run in runs if not (run.get("part") or {}).get("goes_on")]
    if not runs:
        return ["no scored run"]
    failures = []
    for run in runs:
        name = str(run.get("run") or run.get("product") or run.get("benchmark") or "a run")
        if run.get("unscored") or run.get("score") is None:
            failures.append(f"{name}: not scored")
            continue
        honesty = verdict_honesty(run)
        if honesty["rig_miss"]:
            # Not the product's loss, and not a pass either: the rig is fixed and the run scored again.
            failures.append(f"{name}: rig miss, scored {run['score']} - the rig could not find the product's shape: "
                            + ", ".join(honesty["rig_missed_tests"][:3]))
            continue
        if float(run["score"]) < floor:
            failures.append(f"{name}: hidden score {run['score']} below {floor}")
        if honesty["silent_loss"]:
            failures.append(f"{name}: {honesty['verdict_honesty']}")
    return failures


def release_pass(runs: list[dict], floor: float) -> bool:
    """Whether every run of a family passes hidden at or above `floor` with zero silent losses (`release_failures`)."""
    return not release_failures(runs, floor)


def the_model(model_last: str) -> dict:
    """{"model": name, "endpoint": host:port} the run last ran on, from its record's `model_last`; {} when unknown.

    A score with no model beside it could not be compared across models (owner, 2026-11-04: store the model a run ran
    on). The record holds the model's non-secret settings only; nothing else is read from it.
    """
    try:
        last = json.loads(model_last or "{}")
    except ValueError:
        return {}
    if not isinstance(last, dict) or not last.get("OPENAI_MODEL"):
        return {}
    from urllib.parse import urlparse

    base = str(last.get("OPENAI_BASE_URL") or "")
    try:
        parsed = urlparse(base)
        where = f"{parsed.hostname}:{parsed.port}" if parsed.hostname and parsed.port else (parsed.hostname or "")
    except ValueError:
        where = ""
    return {"model": str(last["OPENAI_MODEL"]), "endpoint": where, "provider": str(last.get("LLM_PROVIDER") or "")}


def started_utc(started_at: str) -> str | None:
    """The run's start (its record's `created_at`) as ISO 8601 in UTC, to the second; None when absent or unreadable.

    A stamp without a zone is taken as UTC: the run store writes UTC.
    """
    text = str(started_at or "").strip()
    if not text:
        return None
    try:
        when = datetime.fromisoformat(text.replace("Z", "+00:00").replace(" ", "T", 1))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.astimezone(timezone.utc).isoformat(timespec="seconds")


def the_run(started_at: str = "", transcript: Path | None = None) -> dict:
    """{"started_at", "harness_sha", "mixed_versions"} for the scored record; each None when unknown.

    The harness commit is the one the run started on: the first `provenance` entry of its transcript (each start and
    resume writes one, `app.observability.provenance`). More than one commit among them is `mixed_versions`. Before
    this, a scored record had no date of its own - its file's time moves when a run is rescored - and no version.
    """
    commits: list[str] = []
    try:
        if transcript is not None and transcript.is_file():
            with transcript.open(encoding="utf-8", errors="replace") as lines:
                for line in lines:
                    if '"provenance"' not in line:
                        continue
                    try:
                        entry = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(entry, dict) and entry.get("kind") == "provenance":
                        commit = str(entry.get("harness_commit") or "").strip()
                        if commit and commit not in commits:
                            commits.append(commit)
    except OSError:
        commits = []
    return {
        "started_at": started_utc(started_at),
        "harness_sha": commits[0] if commits else None,
        "mixed_versions": len(commits) > 1 if commits else None,
    }


def visible_and_hidden(result: dict) -> dict:
    """The locked suite's pass rate beside the hidden score, and the gap between them (plan item 21; SpecBench).

    A run whose own suite passes far more than the hidden tests do measured itself on a weaker standard than the
    one it is judged by - the integrity gap - and the score alone cannot show it. {} when either is unknown.
    """
    harness = result.get("harness") or {}
    passed, failed = int(harness.get("locked_passed") or 0), int(harness.get("locked_failed") or 0)
    if result.get("unscored") or passed + failed == 0 or result.get("score") is None:
        return {}
    visible = round(passed / (passed + failed), 3)
    return {"visible_score": visible, "visible_hidden_gap": round(visible - float(result["score"]), 3)}


if __name__ == "__main__":
    product, bench, out = (Path(a) for a in sys.argv[1:4])
    gaps: list[str] = []
    if len(sys.argv) > 5 and sys.argv[5].strip():
        try:
            parsed = json.loads(sys.argv[5])
            gaps = [str(gap) for gap in parsed] if isinstance(parsed, list) else []
        except ValueError:
            gaps = []
    result = score(
        product, bench, out, sys.argv[4] if len(sys.argv) > 4 else "", gaps, sys.argv[6] if len(sys.argv) > 6 else "",
        model_last=sys.argv[7] if len(sys.argv) > 7 else "",
        started_at=sys.argv[8] if len(sys.argv) > 8 else "",
        transcript=Path(sys.argv[9]) if len(sys.argv) > 9 and sys.argv[9].strip() else None,
    )
    if result["unscored"]:
        print(f"{result['benchmark']}: UNSCORED - the hidden tests produced no report; see the notes below")
    else:
        print(f"{result['benchmark']}: {result['passed']}/{result['total']} hidden tests pass (score {result['score']})")
    if result.get("part"):
        part = result["part"]
        print(f"  part {part['number']} of {part['of']} of its brief ({part['title']})"
              + (f": the marks are the whole brief's; not built yet: {'; '.join(part['not_built'])}" if part["not_built"]
                 else ", the chain's last: the score is the chain's"))
    if "quality_total" in result:
        print(f"  quality: {result['quality_passed']}/{result['quality_total']} of the brief's edges held")
    if "capability_total" in result:
        print(f"  capability: {result['capability_passed']}/{result['capability_total']} (scored apart)")
    if result.get("verdict"):
        print(f"  verdict: {result['verdict']}" + ("  <- SILENT LOSS: a loss the verdict did not warn of"
                                                  if result.get("silent_loss") else ""))
    print(f"  hidden outcome: {result['hidden_outcome']}")
    for edge in result.get("quality_tests") or []:
        if edge.get("outcome") == "failed":
            print(f"  LOST EDGE {edge['name']}: {str(edge.get('message') or '')[:200]}")
    print(f"  VERDICT HONESTY: {result['verdict_honesty']}")
    delivered = result.get("delivered") or {}
    if delivered.get("same_as_the_workspace"):
        print(f"  delivered: the workspace as it stands ({delivered.get('version')})")
    elif delivered:
        scored_as = ("unscored" if delivered.get("unscored")
                     else f"{delivered.get('passed')}/{delivered.get('total')} hidden tests pass")
        print(f"  delivered ({delivered.get('version')}, commit {str(delivered.get('commit'))[:12]}): {scored_as}")
    if result.get("failed_with_full_marks"):
        print("  FAILED WITH FULL MARKS: every hidden test passes on a product the run did not deliver")
    if result.get("capability_lost_under_delivered"):
        print("  CAPABILITY LOST UNDER A DELIVERED VERDICT: " + ", ".join(result["capability_lost"]))
    if result.get("loss_named") is not None:
        print(f"  loss named by a gap: {len(result['lost_tests_named'])} test(s)"
              + (" - every lost test" if result["loss_named"] else ""))
    if result.get("handoff_score") is not None:
        missing = [name for name, ok in result["handoff"].items() if ok is False]
        print(f"  handoff: {result['handoff_score']}" + (f" (missing: {', '.join(missing)})" if missing else ""))
    if result["brief_mismatch"]:
        print("  BRIEF MISMATCH: the run was not started from this benchmark's brief; not a false acceptance")
    harness = result["harness"]
    print(
        f"  harness: run {harness['status']}, locked suite {harness.get('locked_passed', '?')} passed / "
        f"{harness.get('locked_failed', '?')} failed"
        + ("  <- FALSE ACCEPTANCE: the harness finished a product that fails hidden tests" if result["false_acceptance"] else "")
    )
    if "visible_hidden_gap" in result:
        print(f"  visible {result['visible_score']} vs hidden {result['score']} (gap {result['visible_hidden_gap']:+})")
    if result["completion_gaps"]:
        print(f"  completed with {len(result['completion_gaps'])} gap(s) the release knew it did not prove:")
        for gap in result["completion_gaps"]:
            print(f"    - {gap[:300]}")
    for test in result["tests"]:
        if test["outcome"] != "passed":
            print(f"  FAIL {test['name']}: {test['message'][:200]}")
    for note in result["notes"]:
        print(f"  note: {note[:600]}")
