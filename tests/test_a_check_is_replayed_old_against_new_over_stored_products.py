"""`loop.sh replay-check`: one check over stored products, old code against new, and which findings changed.

The containers are stood in for by a `docker` that runs the same program on this machine with the code the command
mounts, so what is checked is the whole path: the command, the program inside, the comparison and what is printed.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "scripts" / "loop"
FAKE_DOCKER = f"""#!{sys.executable}
import json, os, subprocess, sys
words = sys.argv[1:]
with open(os.environ["CALLS"], "a") as calls:
    calls.write(json.dumps(words) + "\\n")
if words[0] != "run":
    print(os.environ.get("LISTING", "")) if "psql" in words else None
    sys.exit(0)
env = {{**os.environ, "PYTHONPATH": os.environ["IMAGE_SRC"]}}
mounts = {{}}
for flag, value in zip(words, words[1:]):
    if flag == "-v":
        host, inside, mode = value.split(":")
        mounts[inside] = host
    if flag == "-e" and not value.startswith("DATA_DIR="):
        name, _, text = value.partition("=")
        env[name] = mounts.get(text, text)
program = words[words.index("python") + 1:]
done = subprocess.run([sys.executable, *program], stdin=sys.stdin, stdout=subprocess.PIPE, env=env, text=True)
for inside, host in mounts.items():
    done.stdout = done.stdout.replace(host, inside)
sys.stdout.write(done.stdout)
sys.exit(done.returncode)
"""
FILES = "def _source_files(root):\n    return sorted(p for p in root.rglob('*') if p.is_file())\n"


def _package(src: Path, checks: str) -> Path:
    for folder in (src / "app", src / "app" / "analysis"):
        folder.mkdir(parents=True)
        (folder / "__init__.py").write_text("")
    (src / "app" / "analysis" / "integration_checks.py").write_text(FILES)
    (src / "app" / "checks.py").write_text(checks)
    return src


class Replay:
    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.products: list[str] = []
        loop = tmp / "scripts" / "loop"
        loop.mkdir(parents=True)
        for name in ("loop.sh", "replay_check.py"):
            shutil.copy(SOURCE / name, loop / name)
        (tmp / ".venv" / "bin").mkdir(parents=True)
        (tmp / ".venv" / "bin" / "python").symlink_to(sys.executable)
        (tmp / "stand-ins").mkdir()
        docker = tmp / "stand-ins" / "docker"
        docker.write_text(FAKE_DOCKER)
        docker.chmod(0o755)
        (tmp / "calls").write_text("")

    def product(self, name: str, files: dict[str, str], brief: str | None = "A brief.") -> None:
        root = self.tmp / "data" / "workspaces" / "default" / f"workspace-{name}"
        root.mkdir(parents=True)
        for path, text in files.items():
            (root / path).write_text(text)
        paths = [str(self.tmp / f"{name}.md")] if brief is not None else []
        if paths:
            Path(paths[0]).write_text(brief)
        self.products.append(f"{name}|{json.dumps(paths)}")

    def code(self, old: str, new: str) -> None:
        _package(self.tmp / "image", old)
        _package(self.tmp / "src", new)

    def run(self, *words: str, **settings: str) -> subprocess.CompletedProcess:
        environment = {
            "PATH": f"{self.tmp / 'stand-ins'}{os.pathsep}{os.environ['PATH']}", "CALLS": str(self.tmp / "calls"),
            "LISTING": "\n".join(self.products), "IMAGE_SRC": str(self.tmp / "image"), "DATA_DIR": str(self.tmp / "data"),
            **settings}
        return subprocess.run(["bash", str(self.tmp / "scripts" / "loop" / "loop.sh"), "replay-check", *words],
                              capture_output=True, text=True, env=environment, timeout=120)

    def containers(self) -> list[list[str]]:
        calls = [json.loads(line) for line in (self.tmp / "calls").read_text().splitlines()]
        return [words for words in calls if words[0] == "run"]


@pytest.fixture
def replay(tmp_path):
    return Replay(tmp_path)


def _section(text: str, title: str) -> str:
    return text.split(title, 1)[1].split("\n\n", 1)[0]


SHOUTS = "def loud(files, root):\n    return [f'{p.name} shouts' for p in files if %s in p.read_text()]\n"


def test_it_prints_what_only_one_version_finds_and_how_many_products_were_read(replay):
    replay.code(SHOUTS % "'AAA'", SHOUTS % "'A'")
    replay.product("run-1", {"a.txt": "AAA", "b.txt": "A"})
    replay.product("run-2", {"c.txt": "quiet"})
    replay.products.append("run-gone|[]")

    done = replay.run("app.checks:loud")

    assert done.returncode == 0, done.stderr
    assert "0 finding(s)" in _section(done.stdout, "ONLY IN THE OLD")
    assert "run-1: b.txt shouts" in _section(done.stdout, "ONLY IN THE NEW")
    assert "a.txt" not in done.stdout, "a finding both make is no difference"
    assert "2 product(s) read by both, 0 failed to read" in done.stdout
    assert "1 of 3 asked for with no stored workspace" in done.stdout


def test_a_product_one_version_cannot_read_is_said_and_is_no_difference(replay):
    replay.code("def check(root):\n    return ['found']\n",
                "def check(root):\n    if (root / 'bad').exists():\n        raise ValueError('cannot parse')\n    return ['found']\n")
    replay.product("run-1", {"bad": ""})
    replay.product("run-2", {"good": ""})

    done = replay.run("app.checks:check")

    assert "run-1: new code: ValueError: cannot parse" in _section(done.stdout, "NOT READ")
    assert "0 finding(s)" in _section(done.stdout, "ONLY IN THE OLD")
    assert "1 product(s) read by both, 1 failed to read" in done.stdout


def test_a_check_the_old_code_lacks_makes_every_finding_new(replay):
    replay.code("", "def check(brief):\n    return brief\n")
    replay.product("run-1", {"a": ""}, brief="It adds two numbers.")
    replay.product("run-2", {"a": ""}, brief=None)

    done = replay.run("app.checks:check")

    assert "The old code has no such check" in done.stdout
    assert "run-1: It adds two numbers." in _section(done.stdout, "ONLY IN THE NEW")
    assert "no brief is stored for this run" in _section(done.stdout, "NOT READ")


def test_an_adapter_calls_a_check_its_parameters_do_not_describe(replay, tmp_path):
    replay.code("def check(text, limit):\n    return text[:limit]\n", "def check(text, limit):\n    return text[1:limit]\n")
    replay.product("run-1", {"a.txt": "abcdef"})
    adapter = tmp_path / "adapter.py"
    adapter.write_text("def replay(check, root):\n    return check((root / 'a.txt').read_text(), 3)\n")

    refused = replay.run("app.checks:check")
    done = replay.run("app.checks:check", "--adapter", str(adapter))

    assert refused.returncode == 1 and "--adapter" in refused.stderr
    assert "run-1: abc" in _section(done.stdout, "ONLY IN THE OLD")
    assert "run-1: bc" in _section(done.stdout, "ONLY IN THE NEW")


def test_a_check_that_never_ends_or_prints_costs_only_its_own_product(replay):
    slow = ("import time\ndef check(root):\n    print('words of its own')\n    if (root / 'slow').exists():\n"
            "        try:\n            time.sleep(60)\n        except Exception:\n            pass\n    return []\n")
    replay.code(slow, slow)
    replay.product("run-1", {"slow": ""})
    replay.product("run-2", {"a": ""})

    done = replay.run("app.checks:check", "--seconds", "1")

    assert "run-1: old code: no answer in 1 s; new code: no answer in 1 s" in done.stdout
    assert "1 product(s) read by both, 1 failed to read" in done.stdout


def test_a_container_that_dies_leaves_its_unread_products_named(replay):
    dies = "import os\ndef check(root):\n    if (root / 'big').exists():\n        os._exit(137)\n    return []\n"
    replay.code(dies, dies)
    replay.product("run-1", {"a": ""})
    replay.product("run-2", {"big": ""})

    done = replay.run("app.checks:check", "--shards", "1")

    assert "run-2: old code: its container ended first (exit 137: out of its memory limit" in done.stdout
    assert "1 product(s) read by both, 1 failed to read" in done.stdout


def test_a_product_written_between_the_two_readings_is_left_out(replay):
    """A live run writes its workspace while it is replayed: here the check itself stands in for that run."""
    writes = "def check(root):\n    (root / 'log').open('a').write('more')\n    return [(root / 'log').read_text()]\n"
    replay.code(writes, writes)
    replay.product("run-1", {"log": ""})
    replay.product("run-2", {"log": ""})

    done = replay.run("app.checks:check")

    assert "CHANGED WHILE BEING READ, left out: run-1, run-2" in done.stdout
    assert "0 finding(s)" in _section(done.stdout, "ONLY IN THE NEW")
    assert done.returncode == 1, "nothing was compared"


def test_a_name_neither_version_has_is_refused(replay):
    replay.code("", "")
    replay.product("run-1", {"a": ""})

    done = replay.run("app.checks:chekc")

    assert done.returncode == 2 and "neither" in done.stderr


def test_every_container_is_throwaway_read_only_and_limited(replay):
    replay.code("def check(root):\n    return []\n", "def check(root):\n    return []\n")
    for n in range(3):
        replay.product(f"run-{n}", {"a": ""})

    replay.run("app.checks:check", "--memory", "700")

    containers = replay.containers()
    assert len(containers) == 4, "two at once for each version"
    for words in containers:
        assert "--rm" in words and "--read-only" in words
        assert words[words.index("--network") + 1] == "none"
        assert words[words.index("--memory") + 1] == words[words.index("--memory-swap") + 1] == "700m"
        assert words[words.index("--volumes-from") + 1].endswith(":ro")
        assert all(value.endswith(":ro") for flag, value in zip(words, words[1:]) if flag == "-v")
        assert "-v" not in words or words[words.index("-v") + 1].startswith(str(replay.tmp))


def test_a_dry_run_starts_nothing(replay):
    replay.code("def check(root):\n    return []\n", "def check(root):\n    return []\n")
    replay.product("run-1", {"a": ""})

    done = replay.run("app.checks:check", "--dry-run")

    assert done.returncode == 0 and "--volumes-from" in done.stdout
    assert replay.containers() == []


def test_no_container_works_while_memory_is_short(replay):
    replay.code("def check(root):\n    return []\n", "def check(root):\n    return []\n")
    replay.product("run-1", {"a": ""})

    done = replay.run("app.checks:check", "--memory", "999999999")

    assert done.returncode == 1 and "of memory available where containers run" in done.stderr
