"""Tests for processor.py - PDF processing and section grouping."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from definition_extractor_cli.processor import PDFProcessor, ProcessingError


@pytest.fixture
def processor(sample_config, tmp_path: Path) -> PDFProcessor:
    """Create a PDFProcessor with a temp cache dir."""
    return PDFProcessor(sample_config, cache_dir=tmp_path / ".cache")


class TestPDFProcessor:
    def test_init_creates_cache_dir(self, processor: PDFProcessor):
        assert processor.cache_dir.exists()

    def test_process_pdf_missing_file(self, processor: PDFProcessor, tmp_path: Path):
        with pytest.raises(ProcessingError, match="PDF not found"):
            processor.process_pdf(tmp_path / "nonexistent.pdf")

    def test_group_chunks_by_section(self, processor: PDFProcessor):
        chunks = [
            {"text": "Section Title", "headings": [], "page_numbers": [1], "label": "section_header"},
            {"text": "Content under section", "headings": ["Section Title"], "page_numbers": [1], "label": "text"},
            {"text": "More content", "headings": ["Section Title"], "page_numbers": [2], "label": "text"},
            {"text": "Another Section", "headings": [], "page_numbers": [3], "label": "section_header"},
            {"text": "Different content", "headings": ["Another Section"], "page_numbers": [3], "label": "text"},
        ]
        sections = processor._group_chunks_by_section(chunks)

        assert "Section Title" in sections
        assert "Another Section" in sections
        assert len(sections["Section Title"]) == 2
        assert len(sections["Another Section"]) == 1

    def test_cache_round_trip(self, processor: PDFProcessor, tmp_path: Path):
        chunks = [
            {"text": "Test content", "headings": ["Heading"], "page_numbers": [1], "label": "text"},
        ]
        cache_path = tmp_path / ".cache" / "test_cache.json"
        processor._save_cache(cache_path, chunks)

        loaded_sections = processor._load_cached(cache_path)
        assert "Heading" in loaded_sections
        assert loaded_sections["Heading"][0]["text"] == "Test content"

    def test_get_source_info_standard(self, processor: PDFProcessor):
        info = processor.get_source_info("ISO-59004.pdf")
        assert info["source_type"] == "standard"
        assert info["authority_score"] == 0.95

    def test_get_source_info_academic(self, processor: PDFProcessor):
        info = processor.get_source_info("paper-circular-economy.pdf")
        assert info["source_type"] == "academic"
        assert info["authority_score"] == 0.85

    def test_get_source_info_general(self, processor: PDFProcessor):
        info = processor.get_source_info("random-document.pdf")
        assert info["source_type"] == "general"
        assert info["authority_score"] == 0.65

    def test_process_directory_empty(self, processor: PDFProcessor, tmp_path: Path):
        empty_dir = tmp_path / "empty_pdfs"
        empty_dir.mkdir()
        results = processor.process_directory(empty_dir)
        assert results == {}
