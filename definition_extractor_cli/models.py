"""
Data models for Definition Extractor CLI.

Domain-agnostic Pydantic models for extracted definitions, examples,
source attribution, and extraction results.
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class KnowledgeType(str, Enum):
    """Type of knowledge extracted from literature."""

    DEFINITION = "definition"
    EXAMPLE = "example"


class ExtractedDefinition(BaseModel):
    """A definition extracted from a source document."""

    concept_name: str = Field(..., description="Concept this definition belongs to")
    definition_text: str = Field(..., description="The extracted definition text")
    key_elements: list[str] = Field(
        default_factory=list, description="Core components of the definition"
    )
    source_quote: Optional[str] = Field(
        None, description="Direct quote from the source"
    )
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Final confidence (BAML confidence * authority_score)"
    )


class ExtractedExample(BaseModel):
    """An example extracted from a source document."""

    concept_name: str = Field(..., description="Concept this example illustrates")
    example_text: str = Field(..., description="Description of the example")
    source_quote: Optional[str] = Field(
        None, description="Direct quote from the source"
    )
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Final confidence (BAML confidence * authority_score)"
    )


class SourceAttribution(BaseModel):
    """Attribution to a source document and section."""

    source_file: str = Field(..., description="PDF filename")
    source_type: str = Field(..., description="Source type name from config")
    authority_score: float = Field(
        ..., ge=0.0, le=1.0, description="Authority score from config"
    )
    section_name: str = Field(..., description="Document section heading")
    page_numbers: list[int] = Field(
        default_factory=list, description="Page numbers where content was found"
    )


class ConceptResult(BaseModel):
    """Aggregated extraction results for a single concept."""

    concept_name: str = Field(..., description="Internal concept identifier")
    display_name: str = Field(..., description="Human-readable concept name")
    definitions: list[ExtractedDefinition] = Field(default_factory=list)
    examples: list[ExtractedExample] = Field(default_factory=list)
    sources: list[SourceAttribution] = Field(default_factory=list)
    best_definition: Optional[str] = Field(
        None, description="Highest-confidence definition text"
    )
    best_confidence: float = Field(
        default=0.0, description="Confidence of best definition"
    )

    def compute_best(self) -> None:
        """Set best_definition and best_confidence from definitions list."""
        if not self.definitions:
            return
        best = max(self.definitions, key=lambda d: d.confidence)
        self.best_definition = best.definition_text
        self.best_confidence = best.confidence


class ExtractionResult(BaseModel):
    """Complete extraction result for an entire run."""

    project_name: str = Field(..., description="Project name from config")
    extracted_at: str = Field(
        default_factory=lambda: datetime.now().isoformat(),
        description="ISO timestamp of extraction",
    )
    sources_processed: int = Field(default=0)
    concepts: list[ConceptResult] = Field(default_factory=list)
    statistics: dict = Field(default_factory=dict)

    def compute_statistics(self) -> None:
        """Compute summary statistics."""
        total_defs = sum(len(c.definitions) for c in self.concepts)
        total_examples = sum(len(c.examples) for c in self.concepts)
        total_sources = len(
            {s.source_file for c in self.concepts for s in c.sources}
        )
        total_sections = sum(len(c.sources) for c in self.concepts)

        self.statistics = {
            "total_concepts": len(self.concepts),
            "total_definitions": total_defs,
            "total_examples": total_examples,
            "pdfs_processed": self.sources_processed,
            "sections_matched": total_sections,
        }
