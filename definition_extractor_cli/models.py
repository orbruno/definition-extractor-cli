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

    @property
    def best_definition(self) -> Optional[str]:
        """Highest-confidence definition text (computed)."""
        if not self.definitions:
            return None
        return max(self.definitions, key=lambda d: d.confidence).definition_text

    @property
    def best_confidence(self) -> float:
        """Confidence of best definition (computed)."""
        if not self.definitions:
            return 0.0
        return max(self.definitions, key=lambda d: d.confidence).confidence


class ExtractionResult(BaseModel):
    """Complete extraction result for an entire run."""

    project_name: str = Field(..., description="Project name from config")
    extracted_at: str = Field(
        default_factory=lambda: datetime.now().isoformat(),
        description="ISO timestamp of extraction",
    )
    sources_processed: int = Field(default=0)
    concepts: list[ConceptResult] = Field(default_factory=list)

    @property
    def statistics(self) -> dict:
        """Computed summary statistics."""
        total_defs = sum(len(c.definitions) for c in self.concepts)
        total_examples = sum(len(c.examples) for c in self.concepts)
        total_sections = sum(len(c.sources) for c in self.concepts)

        return {
            "total_concepts": len(self.concepts),
            "total_definitions": total_defs,
            "total_examples": total_examples,
            "pdfs_processed": self.sources_processed,
            "sections_matched": total_sections,
        }
