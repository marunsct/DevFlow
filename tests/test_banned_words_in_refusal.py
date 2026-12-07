from __future__ import annotations

import re
import uuid

import pytest

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


@pytest.mark.parametrize("lines", [3, 80], ids=["a short file, shown", "a long file, to be read"])
def test_no_banned_words_in_unseen_file_refusal_prompt(tmp_path, monkeypatch, lines) -> None:
    """The refusal a stage gets for writing over another stage's file it has not seen."""
    from app.agents import stage_memory
    from app.analysis import project_memory
    from app.tools.repository import RepositoryToolError, write_approved_artifact

    stage_memory.forget_everything()
    monkeypatch.setattr(stage_memory, "current_stage_key", lambda: f"t-{uuid.uuid4()}:specialist_ui_ux_0")
    monkeypatch.setattr("app.observability.transcript._stage_from_config", lambda fallback: "specialist_ui_ux_0")
    (tmp_path / "notes-app").mkdir()
    (tmp_path / "notes-app" / "page.html").write_text("".join(f"<p>{n}</p>\n" for n in range(lines)), encoding="utf-8")
    project_memory.record(tmp_path, "notes-app/page.html", "specialist_backend_4")

    with pytest.raises(RepositoryToolError) as refused:
        write_approved_artifact(tmp_path, "notes-app/page.html", "<main></main>\n")
    stage_memory.forget_everything()

    message = str(refused.value)
    assert "'specialist_backend_4' wrote the version there now" in message
    assert not BANNED.search(message)


def _lines_with(text: str, *markers: str) -> list[str]:
    return [line for line in text.splitlines() if any(marker in line for marker in markers)]


def test_no_banned_words_in_read_only_rules() -> None:
    from app.agents import role_agent

    lines = _lines_with(role_agent._READ_ONLY_RULES, "Do not call tools to edit or write files",
                        "Any code or verification changes")
    assert lines and not [line for line in lines if BANNED.search(line)]


def test_no_banned_words_in_technical_lead_file_modification_rules() -> None:
    from app.agents import technical_lead

    lines = _lines_with(technical_lead._SYSTEM_PROMPT, "Do not modify application source code",
                        "Do not attempt to change repository files directly")
    assert lines and not [line for line in lines if BANNED.search(line)]
