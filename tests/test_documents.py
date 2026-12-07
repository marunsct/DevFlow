"""The product-document reader parses the brief formats it supports, refuses the rest and enforces size limits."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document

from app.documents import DocumentReadError, DocumentSizeExceeded, read_document


@pytest.mark.parametrize("name, source_type", [("brief.md", "markdown"), ("brief.txt", "text")])
def test_a_text_brief_is_read_as_its_text(tmp_path: Path, name: str, source_type: str) -> None:
    file_path = tmp_path / name
    file_path.write_text("# Mission statement\n\nShip a **useful** product.\n", encoding="utf-8")

    result = read_document(file_path)

    assert result.source_type == source_type
    assert "Mission statement" in result.text and "useful" in result.text
    assert result.truncated is False


def test_a_word_brief_is_read_as_its_paragraphs(tmp_path: Path) -> None:
    file_path = tmp_path / "brief.docx"
    doc = Document()
    doc.add_paragraph("The workflow should read Word input safely.")
    doc.save(file_path)

    result = read_document(file_path)

    assert result.source_type == "docx"
    assert "Word input safely" in result.text
    assert result.truncated is False


def test_an_unsupported_extension_is_refused(tmp_path: Path) -> None:
    file_path = tmp_path / "brief.unknown"
    file_path.write_text("name,value\n", encoding="utf-8")

    with pytest.raises(DocumentReadError):
        read_document(file_path)


def test_an_oversized_file_is_refused_before_it_reaches_a_model(tmp_path: Path) -> None:
    file_path = tmp_path / "large.md"
    file_path.write_text("A" * 2048, encoding="utf-8")

    with pytest.raises(DocumentSizeExceeded):
        read_document(file_path, max_file_size_bytes=128)


def test_text_cut_at_the_limit_says_it_was_cut(tmp_path: Path) -> None:
    file_path = tmp_path / "truncated.txt"
    file_path.write_text("word " * 6000, encoding="utf-8")

    result = read_document(file_path, max_text_chars=200)

    assert result.truncated is True
    assert "truncated" in result.truncation_note.lower()
