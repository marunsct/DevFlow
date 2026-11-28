"""A file that holds no text is named as one by the workspace listing and the tools (LF.1703).

Measured on one run: a Go build's output sat beside the source as `notes-api/notes_api`, listed as
`notes-api/notes_api (large)`. A re-planning lead took it for a stray folder and spent 12 calls on it: `ls` (told "it
is a file, so it exists; read_file reads it"), `grep`, and a read answered "'utf-8' codec can't decode byte 0xb9".
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.agents.workspace_backend import WorkspaceBackend
from app.agents.workspace_digest import render_workspace_digest

#: The start of a compiled program, as a build writes it.
PROGRAM = b"\x7fELF\x02\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x02\x00>\x00\xb9\x8f" + bytes(range(256)) * 40


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "notes-api").mkdir()
    (tmp_path / "notes-api" / "main.go").write_text("package main\n\nfunc main() {}\n", encoding="utf-8")
    (tmp_path / "notes-api" / "notes_api").write_bytes(PROGRAM)
    (tmp_path / "notes-api" / "notes.md").write_text("Notes keep a title and a body - café, naïve.\n", encoding="utf-8")
    return tmp_path


def test_the_listing_names_a_build_s_output_as_binary(root):
    listing = render_workspace_digest(root)

    [line] = [line for line in listing.splitlines() if "notes-api/notes_api" in line]
    assert "binary" in line and "not text" in line
    assert not any("binary" in line for line in listing.splitlines() if "notes.md" in line or "main.go" in line)


def test_a_read_of_it_says_it_holds_no_text(root):
    result = WorkspaceBackend(str(root), virtual_mode=True).read("/notes-api/notes_api")

    assert "binary" in str(result.error) and "codec" not in str(result.error)


def test_listing_it_as_a_folder_does_not_say_read_file_reads_it(root):
    result = WorkspaceBackend(str(root), virtual_mode=True).ls("/notes-api/notes_api")

    assert "binary" in str(result.error) and "read_file reads it" not in str(result.error)
