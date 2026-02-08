"""
PDF Processor for Definition Extractor CLI.

Uses Docling to convert PDFs into structured sections with text chunks.
Caches processed results to avoid reprocessing on subsequent runs.
"""

import hashlib
import json
import logging
from collections import defaultdict
from pathlib import Path
from typing import Any, Optional

from .config import ProjectConfig

logger = logging.getLogger(__name__)


class ProcessingError(Exception):
    """Raised when PDF processing fails."""


class PDFProcessor:
    """
    Process PDFs using Docling and group content into sections.

    Handles:
    - PDF conversion via Docling
    - Section grouping from Docling output
    - Caching of processed results
    - Source type detection via config patterns
    """

    def __init__(
        self,
        config: ProjectConfig,
        cache_dir: Optional[Path] = None,
        converter: Any = None,
    ):
        """
        Initialize PDF processor.

        Args:
            config: Project configuration for source type patterns.
            cache_dir: Directory for cached Docling JSON. Defaults to {output_dir}/.cache/
            converter: Optional Docling DocumentConverter instance (for testing/DI).
        """
        self.config = config
        self.cache_dir = cache_dir or Path(config.settings.output_dir) / ".cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._converter = converter

    def process_pdf(self, pdf_path: Path) -> dict[str, list[dict]]:
        """
        Process a single PDF and return grouped sections.

        Args:
            pdf_path: Path to the PDF file.

        Returns:
            Dict of {section_name: [chunks]}.

        Raises:
            ProcessingError: If the PDF cannot be found or processed.
        """
        if not pdf_path.exists():
            raise ProcessingError(f"PDF not found: {pdf_path}")

        cache_path = self._get_cache_path(pdf_path)

        if cache_path.exists():
            logger.info(f"Loading cached result: {pdf_path.name}")
            return self._load_cached(cache_path)

        logger.info(f"Processing PDF with Docling: {pdf_path.name}")
        try:
            converter = self._get_converter()
            result = converter.convert(str(pdf_path))
            doc = result.document

            chunks = self._extract_chunks(doc)
            sections = self._group_chunks_by_section(chunks)

            self._save_cache(cache_path, chunks)

            logger.info(
                f"Processed {pdf_path.name}: {len(chunks)} chunks, {len(sections)} sections"
            )
            return sections

        except ProcessingError:
            raise
        except Exception as e:
            raise ProcessingError(f"Docling processing failed for {pdf_path.name}: {e}") from e

    def process_directory(self, pdf_dir: Path) -> dict[str, dict[str, list[dict]]]:
        """
        Process all PDFs in a directory.

        Args:
            pdf_dir: Directory containing PDF files.

        Returns:
            Dict of {filename: {section_name: [chunks]}}
        """
        pdf_files = sorted(pdf_dir.glob("*.pdf"))
        if not pdf_files:
            logger.warning(f"No PDF files found in {pdf_dir}")
            return {}

        results: dict[str, dict[str, list[dict]]] = {}
        for pdf_path in pdf_files:
            try:
                sections = self.process_pdf(pdf_path)
                results[pdf_path.name] = sections
            except ProcessingError as e:
                logger.error(str(e))
                continue

        return results

    def get_source_info(self, filename: str) -> dict[str, Any]:
        """
        Get source type info for a PDF filename.

        Args:
            filename: PDF filename to match against config patterns.

        Returns:
            Dict with source_type name and authority_score.
        """
        source_type = self.config.get_source_type(filename)
        if source_type:
            return {
                "source_type": source_type.name,
                "authority_score": source_type.authority_score,
            }
        return {"source_type": "unknown", "authority_score": 0.5}

    def _get_converter(self) -> Any:
        """Lazy load the Docling DocumentConverter on first use."""
        if self._converter is None:
            from docling.document_converter import DocumentConverter

            logger.debug("Initializing Docling DocumentConverter...")
            self._converter = DocumentConverter()
            logger.debug("DocumentConverter initialized")
        return self._converter

    def _extract_chunks(self, doc: Any) -> list[dict]:
        """Extract text chunks from a Docling document object."""
        chunks: list[dict] = []

        for item in doc.iterate_items():
            text_content = item.text if hasattr(item, "text") else ""
            if not text_content or not text_content.strip():
                continue

            headings: list[str] = []
            page_numbers: list[int] = []

            if hasattr(item, "prov") and item.prov:
                for prov in item.prov:
                    if hasattr(prov, "page_no"):
                        page_numbers.append(prov.page_no)

            parent = item.parent if hasattr(item, "parent") else None
            if parent and hasattr(parent, "text"):
                headings.append(parent.text)

            label = item.label if hasattr(item, "label") else "text"

            if label in ("section_header", "title"):
                headings = [text_content]

            chunks.append({
                "text": text_content,
                "headings": headings,
                "page_numbers": sorted(set(page_numbers)),
                "label": label,
            })

        return chunks

    def _group_chunks_by_section(
        self, chunks: list[dict]
    ) -> dict[str, list[dict]]:
        """Group chunks by their section heading."""
        sections: dict[str, list[dict]] = defaultdict(list)
        current_section = "Document Start"

        for chunk in chunks:
            label = chunk.get("label", "text")

            if label in ("section_header", "title"):
                current_section = chunk["text"]
                continue

            if chunk.get("headings"):
                current_section = chunk["headings"][0]

            sections[current_section].append({
                "text": chunk["text"],
                "pages": chunk.get("page_numbers", []),
                "headings": chunk.get("headings", [current_section]),
            })

        return dict(sections)

    def _get_cache_path(self, pdf_path: Path) -> Path:
        """Generate a cache file path based on PDF content hash."""
        file_hash = hashlib.sha256(pdf_path.read_bytes()).hexdigest()[:12]
        return self.cache_dir / f"{pdf_path.stem}_{file_hash}.json"

    def _save_cache(self, cache_path: Path, chunks: list[dict]) -> None:
        """Save processed chunks to cache."""
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(chunks, f, ensure_ascii=False, indent=2)

    def _load_cached(self, cache_path: Path) -> dict[str, list[dict]]:
        """Load cached chunks and re-group into sections."""
        with open(cache_path, "r", encoding="utf-8") as f:
            chunks = json.load(f)
        return self._group_chunks_by_section(chunks)
