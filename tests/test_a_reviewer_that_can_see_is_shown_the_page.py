"""A milestone reviewer whose model reads images is shown the page; one that cannot is not.

Every check of a product was about function, and two mechanical checks now
catch a page nothing styled and one wider than a phone. Whether the page
matches its interface design takes eyes: the page probe keeps a screenshot at a
desktop's width and a phone's, and a reviewer that can see is given both. A
model that cannot is sent nothing - a refused request would cost the stage.
"""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.agents.page_screenshots import MOST_BYTES, with_the_page_screenshots
from app.models.vision import reads_images
from app.stacks import contract, pack_named

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _settings(provider: str = "local", name: str = "m", choice: str = "auto") -> SimpleNamespace:
    return SimpleNamespace(llm_provider=provider, model_name=name, model_reads_images=choice)


@pytest.mark.parametrize(("provider", "name", "choice", "sees"), [
    ("anthropic", "claude-sonnet-5-5", "auto", True),
    ("gemini", "gemini-2.5-pro", "auto", True),
    ("local", "qwen2.5-vl-7b-instruct", "auto", True),
    ("local", "llava-v1.6-mistral-7b", "auto", True),
    ("openai", "gpt-4o-mini", "auto", True),
    ("local", "Qwen/Qwen3-VL-30B-A3B", "auto", True),
    ("local", "openai/gpt-oss-20b", "auto", False),
    ("local", "qwen3.6-35b-a3b-mtp", "auto", False),
    ("local", "zai-org/glm-4.7-flash", "auto", False),
    ("local", "mystery-model", "auto", False),
    # The owner's word decides.
    ("local", "mystery-model", "yes", True),
    ("anthropic", "claude-sonnet-5-5", "no", False),
])
def test_whether_the_model_sees_is_known_by_family_or_by_the_owner_s_word(provider, name, choice, sees) -> None:
    assert bool(reads_images(_settings(provider, name, choice))) is sees


def _with_screenshots(root: Path, sizes: tuple[int, int] = (64, 64)) -> None:
    contract.write(root, pack_named("browser-javascript"), "notes", "Notes")
    folder = root / "notes" / "test-results"
    folder.mkdir(parents=True)
    for name, size in zip(("page-desktop.png", "page-phone.png"), sizes):
        (folder / name).write_bytes(PNG[:8] + b"\x00" * size)


REQUEST = {"messages": [{"role": "user", "content": "Review the milestone."}]}


class TestTheReviewIsShown:
    @pytest.fixture(autouse=True)
    def mock_reads_images(self, monkeypatch) -> None:
        import app.models.vision
        monkeypatch.setattr(app.models.vision, "the_reviewer_reads_images", lambda: True)

    def test_both_screenshots_follow_the_text_with_the_design(self, tmp_path) -> None:
        _with_screenshots(tmp_path)

        sent = with_the_page_screenshots(REQUEST, tmp_path, ["Below 600px the form sits above the list."])

        parts = sent["messages"][-1]["content"]
        assert parts[0]["type"] == "text" and parts[0]["text"].startswith("Review the milestone.")
        assert "Below 600px the form sits above the list." in parts[0]["text"]
        assert [p["type"] for p in parts[1:]] == ["image_url", "image_url"]
        assert parts[1]["image_url"]["url"].startswith("data:image/png;base64,")

    def test_none_kept_leaves_the_request_as_it_was(self, tmp_path) -> None:
        assert with_the_page_screenshots(REQUEST, tmp_path) is REQUEST

    def test_one_too_large_to_send_is_left_out(self, tmp_path) -> None:
        _with_screenshots(tmp_path, sizes=(64, MOST_BYTES + 1))

        parts = with_the_page_screenshots(REQUEST, tmp_path)["messages"][-1]["content"]

        assert len(parts) == 2 and "a desktop's width" in parts[0]["text"]

    def test_the_note_names_no_product_and_no_control(self, tmp_path) -> None:
        _with_screenshots(tmp_path)
        text = with_the_page_screenshots(REQUEST, tmp_path)["messages"][-1]["content"][0]["text"].lower()

        for word in ("task", "tasks", "to-do", "todo", "button", "click", "checkbox"):
            assert not re.search(rf"\b{word}\b", text), word

    def test_when_the_reviewer_cannot_read_images_none_are_sent(self, tmp_path, monkeypatch) -> None:
        _with_screenshots(tmp_path)
        import app.models.vision
        monkeypatch.setattr(app.models.vision, "the_reviewer_reads_images", lambda: False)
        
        sent = with_the_page_screenshots(REQUEST, tmp_path)
        
        assert sent is REQUEST



def test_the_owner_s_setting_is_read_as_said_and_defaults_to_auto() -> None:
    from app.config import load_settings

    assert load_settings({"MODEL_READS_IMAGES": "Yes"}).model_reads_images == "yes"
    assert load_settings({}).model_reads_images == "auto"
