"""Stack knowledge outside the stack layer only falls (root-cause review 2026-12-12, sections 5.2 and 5.4, item T4).

The harness is meant to keep what it knows about a language, a toolchain or a test runner in `src/app/stacks/` and
`src/app/plugins/` (packs, the language table, the seed guidance). The review counted the code lines outside them
that name a stack's tools or manifests and found them spread over most of the core: most stack-shaped fixes landed
in shared code. This guard is a ratchet on that count. Each line of `src/app/**/*.py` outside those two folders that
names a token below is counted once, per file; comments and docstrings are prose and are left out, string literals
(prompts, commands) and identifiers are counted.

It fails when the total rises above the committed baseline, or when a file the baseline does not list names a token.
A file that fell is printed, and the baseline is lowered in the same commit with:

    python tests/test_stack_tokens_outside_stacks_only_fall.py --write-baseline

Never raise the baseline to make room: move the knowledge behind the stack layer instead.
"""
from __future__ import annotations

import ast
import io
import json
import re
import sys
import tokenize
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "app"
#: The stack layer: what is named inside these is where it belongs.
STACK_LAYER = ("stacks", "plugins")
BASELINE = ROOT / "tests" / "baselines" / "stack_tokens_outside_stacks.json"
WRITE = "--write-baseline"

#: The tokens, defined once. Words are matched whole, `_`, `-`, `/` and `.` counting as separators so that identifiers
#: (`_pytest`, `is_python`) and paths count; a few English words that are also commands (`go`, `node`, `bundle`) are
#: matched only in their stack spellings. Two runners' names are left out on purpose, as the harness's own and not a
#: product's stack: JUnit XML is its runner-neutral report format (`app.acceptance.junit`), and Playwright its browser
#: acceptance driver (the review's second axis, a driver per kind of product). Counting them would push code away
#: from the agnostic path.
PACKAGE_MANAGERS_AND_BUILD_TOOLS = (
    "npm", "npx", "pnpm", "yarn", "pip", "pip3", "pipx", "poetry", "uv", "cargo", "rustup", "maven", "mvn", "gradle",
    "composer", "bundler", "bundle exec", "gem", "rake", "dotnet", "nuget", "msbuild", "go build", "go test", "go run",
    "go vet", "go mod", "go get", "gofmt", "gopls", "tsc", "vite", "webpack", "esbuild",
)
MANIFESTS = (
    "package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "pyproject.toml", "requirements.txt",
    "setup.py", "setup.cfg", "Pipfile", "poetry.lock", "uv.lock", "Cargo.toml", "Cargo.lock", "go.mod", "go.sum",
    "pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "Gemfile", "Gemfile.lock", "composer.json",
    "composer.lock", "tsconfig.json", "node_modules",
)
#: Manifest suffixes, matched at the end of any file name (`App.csproj`).
MANIFEST_SUFFIXES = ("csproj", "sln", "gemspec")
TEST_RUNNERS = (
    "pytest", "unittest", "jest", "vitest", "mocha", "karma", "surefire", "phpunit", "rspec", "minitest",
    "nextest", "gotestsum", "xunit", "nunit", "node:test", "node --test", "cargo test", "dotnet test",
)
LANGUAGE_RUNTIMES = (
    "python", "python3", "nodejs", "deno", "bun", "ruby", "php", "java", "javac", "kotlin", "kotlinc", "rust",
    "rustc", "golang", "csharp", "typescript", "javascript", "swift",
)
TOKENS = (*PACKAGE_MANAGERS_AND_BUILD_TOOLS, *MANIFESTS, *TEST_RUNNERS, *LANGUAGE_RUNTIMES)


def _spelled(token: str) -> str:
    return r"\s+".join(re.escape(word) for word in token.split())


#: One expression for every token, case ignored.
PATTERN = re.compile(
    r"(?<![A-Za-z0-9])(?:" + "|".join(_spelled(t) for t in sorted(TOKENS, key=len, reverse=True)) + r")(?![A-Za-z0-9])"
    r"|\.(?:" + "|".join(MANIFEST_SUFFIXES) + r")(?![A-Za-z0-9])",
    re.I,
)


def _prose_lines(tree: ast.AST) -> set[int]:
    """The lines of every docstring: a string standing alone as a statement (module, class, function, attribute)."""
    lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            lines.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))
    return lines


def lines_naming_a_stack(source: str) -> list[int]:
    """The 1-based lines of `source` whose code (comments and docstrings left out) names a stack token."""
    lines = source.splitlines()
    try:
        with warnings.catch_warnings():  # a source's invalid escape is its own business, not this count's
            warnings.simplefilter("ignore", SyntaxWarning)
            prose = _prose_lines(ast.parse(source))
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.COMMENT:
                row, column = token.start
                lines[row - 1] = lines[row - 1][:column]
    except (SyntaxError, tokenize.TokenError, IndentationError):
        prose = set()
    return [number for number, text in enumerate(lines, start=1)
            if number not in prose and PATTERN.search(text)]


def counts(source_root: Path = SOURCE, root: Path = ROOT) -> dict[str, int]:
    """Lines naming a stack token, per file under `source_root` outside the stack layer; files with none left out."""
    found: dict[str, int] = {}
    for path in sorted(source_root.rglob("*.py")):
        relative = path.relative_to(source_root)
        if relative.parts and relative.parts[0] in STACK_LAYER:
            continue
        number = len(lines_naming_a_stack(path.read_text(encoding="utf-8", errors="replace")))
        if number:
            found[path.relative_to(root).as_posix()] = number
    return found


def compared(now: dict[str, int], baseline: dict) -> tuple[list[str], dict[str, tuple[int, int]]]:
    """(problems, fallen): why `now` breaks the ratchet, and each file below its baseline as (baseline, now)."""
    files = baseline.get("files") or {}
    problems: list[str] = []
    total, ceiling = sum(now.values()), int(baseline.get("total") or 0)
    if total > ceiling:
        risen = {name: (files.get(name, 0), number) for name, number in now.items() if number > files.get(name, 0)}
        problems.append(f"stack tokens outside the stack layer rose from {ceiling} to {total} lines; "
                        f"files above their baseline (baseline, now): {risen}")
    new = {name: number for name, number in now.items() if name not in files}
    if new:
        problems.append(f"files outside the stack layer that name stack tokens and are not in the baseline: {new}")
    fallen = {name: (number, now.get(name, 0)) for name, number in files.items() if now.get(name, 0) < number}
    return problems, fallen


def baseline_of(now: dict[str, int]) -> dict:
    return {"total": sum(now.values()), "files": dict(sorted(now.items()))}


def test_stack_tokens_outside_the_stack_layer_only_fall():
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    problems, fallen = compared(counts(), baseline)
    if fallen:
        warnings.warn(f"stack tokens fell in {len(fallen)} file(s) (baseline, now): {fallen}; lower the baseline: "
                      f"python {Path(__file__).relative_to(ROOT).as_posix()} {WRITE}", stacklevel=1)
    assert not problems, "\n".join(problems) + (
        "\nMove the stack knowledge behind src/app/stacks/ or src/app/plugins/ (a pack, the language table, seed.py).")


def test_a_line_naming_a_tool_is_counted_and_prose_is_not():
    source = (
        '"""Runs pytest, as a docstring says."""\n'
        "# npm in a comment\n"
        "COMMAND = ['npm', 'test']  # and a comment after it\n"
        "def _pytest(text):\n"
        "    '''pytest in a function docstring.'''\n"
        "    return 'go.mod' in text or text.endswith('App.csproj')\n"
        "WORDS = 'a node of the graph, a bundle of fixes, go on'\n"
        "def run(language):\n"
        "    return language == 'Python'\n"
    )
    assert lines_naming_a_stack(source) == [3, 4, 6, 9]


def test_the_guard_fails_when_a_core_file_gains_a_token_and_passes_when_one_falls(tmp_path):
    source = tmp_path / "src" / "app"
    (source / "graph").mkdir(parents=True)
    (source / "stacks").mkdir()
    core = source / "graph" / "flow.py"
    core.write_text("def run(command):\n    return command\n")
    (source / "stacks" / "pack.py").write_text("UNIT = ['cargo', 'nextest', 'run']\n")
    baseline = baseline_of(counts(source, tmp_path))
    assert baseline == {"total": 0, "files": {}}

    core.write_text("def run(command):\n    return command + ['--junitxml', 'pytest.xml']\n")
    problems, _ = compared(counts(source, tmp_path), baseline)
    assert len(problems) == 2 and "rose from 0 to 1" in problems[0] and "src/app/graph/flow.py" in problems[1]

    raised = baseline_of(counts(source, tmp_path))
    core.write_text("def run(command):\n    return command\n")
    problems, fallen = compared(counts(source, tmp_path), raised)
    assert problems == [] and fallen == {"src/app/graph/flow.py": (1, 0)}


if __name__ == "__main__":
    if WRITE not in sys.argv[1:]:
        found = counts()
        print(f"{sum(found.values())} lines in {len(found)} files name stack tokens outside the stack layer")
        sys.exit(0)
    found = counts()
    BASELINE.parent.mkdir(parents=True, exist_ok=True)
    BASELINE.write_text(json.dumps(baseline_of(found), indent=1) + "\n", encoding="utf-8")
    print(f"baseline written: {sum(found.values())} lines in {len(found)} files ({BASELINE.relative_to(ROOT)})")
