"""A product that names the harness's own home folder is refused at the write and blocks its release.

Measured on a C# run: offline restores failed, a re-planned work order had a `nuget.config` point NuGet at
`/workspace/.agent-home/.nuget/packages/` - the sandbox's own cache - and the product passed its whole suite inside
the harness and failed to restore anywhere else: 0 of 9 hidden tests, and the run was delivered.
"""
from __future__ import annotations

import re

import pytest

from app.completion_verdict import is_blocking
from app.graph import delivery
from app.tools.repository import RepositoryToolError, write_approved_artifact

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
NUGET = ('<configuration><packageSources><add key="local" value="/workspace/.agent-home/.nuget/packages/" />'
         '</packageSources></configuration>\n')


def test_a_product_file_naming_the_harness_s_home_is_refused(tmp_path):
    (tmp_path / "notes-api").mkdir()

    with pytest.raises(RepositoryToolError) as refused:
        write_approved_artifact(tmp_path, "notes-api/nuget.config", NUGET)

    assert not (tmp_path / "notes-api" / "nuget.config").exists()
    assert ".agent-home" in str(refused.value) and not BANNED.search(str(refused.value))


def test_a_product_that_still_names_it_has_a_blocking_gap_at_release(tmp_path):
    (tmp_path / ".project-directory").write_text("notes-api\n")
    (tmp_path / "notes-api").mkdir()
    (tmp_path / "notes-api" / "nuget.config").write_text(NUGET)
    (tmp_path / "notes-api" / ".agent-home" / ".nuget").mkdir(parents=True)
    (tmp_path / "notes-api" / ".agent-home" / ".nuget" / "x.json").write_text('".agent-home"')

    gaps = delivery._the_harness_s_own_folders_named(tmp_path)

    assert gaps and "notes-api/nuget.config" in gaps[0] and ".agent-home/.nuget" not in gaps[0]
    assert is_blocking(gaps[0])


def test_a_product_that_does_not_name_it_has_no_gap(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "main.py").write_text("print('hello')\n")

    assert delivery._the_harness_s_own_folders_named(tmp_path) == []


@pytest.mark.parametrize("log", ["startup-test-1.log", "logs/server.log", "server.log.1"])
def test_a_log_a_test_or_a_start_wrote_naming_the_harness_s_home_is_no_gap(tmp_path, log):
    """Measured on a service run (10 of 10 hidden tests): its unit tests wrote `startup-test-*.log` into the project
    folder, each log carried the sandbox's `.agent-home` path, and the release read them as the product depending on
    the harness's folder - the run's only blocking gap. A log is what a run printed, not what the product loads."""
    (tmp_path / ".project-directory").write_text("rooms-api\n")
    (tmp_path / "rooms-api" / "src").mkdir(parents=True)
    (tmp_path / "rooms-api" / "src" / "server.js").write_text("require('http').createServer().listen(process.env.PORT)\n")
    (tmp_path / "rooms-api" / log).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / "rooms-api" / log).write_text("npm warn cache /workspace/.agent-home/.npm/_cacache\nlistening on 3000\n")

    assert delivery._the_harness_s_own_folders_named(tmp_path) == []


def test_a_start_line_naming_the_harness_s_home_beside_a_log_is_still_a_gap(tmp_path):
    (tmp_path / ".project-directory").write_text("rooms-api\n")
    (tmp_path / "rooms-api").mkdir()
    (tmp_path / "rooms-api" / "start.sh").write_text("#!/bin/sh\nexec /workspace/.agent-home/.local/bin/serve\n")
    (tmp_path / "rooms-api" / "startup-test-1.log").write_text("/workspace/.agent-home/.npm\n")

    gaps = delivery._the_harness_s_own_folders_named(tmp_path)

    assert len(gaps) == 1 and "rooms-api/start.sh" in gaps[0] and ".log" not in gaps[0]
