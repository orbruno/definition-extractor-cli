"""Tests for models.py - Pydantic data models."""

from definition_extractor_cli.models import (
    ConceptResult,
    ExtractionResult,
    ExtractedDefinition,
    ExtractedExample,
    KnowledgeType,
    SourceAttribution,
)


class TestKnowledgeType:
    def test_values(self):
        assert KnowledgeType.DEFINITION == "definition"
        assert KnowledgeType.EXAMPLE == "example"


class TestExtractedDefinition:
    def test_creation(self):
        d = ExtractedDefinition(
            concept_name="test_concept",
            definition_text="Test is defined as...",
            key_elements=["element_a", "element_b"],
            source_quote="Test is defined as...",
            confidence=0.85,
        )
        assert d.concept_name == "test_concept"
        assert len(d.key_elements) == 2
        assert d.confidence == 0.85

    def test_confidence_bounds(self):
        import pytest

        with pytest.raises(Exception):
            ExtractedDefinition(
                concept_name="x",
                definition_text="x",
                confidence=1.5,
            )


class TestExtractedExample:
    def test_creation(self):
        e = ExtractedExample(
            concept_name="test_concept",
            example_text="Company X did Y",
            confidence=0.7,
        )
        assert e.concept_name == "test_concept"
        assert e.source_quote is None


class TestSourceAttribution:
    def test_creation(self):
        s = SourceAttribution(
            source_file="ISO-59004.pdf",
            source_type="standard",
            authority_score=0.95,
            section_name="Terms and Definitions",
            page_numbers=[3, 4, 5],
        )
        assert s.source_file == "ISO-59004.pdf"
        assert s.authority_score == 0.95


class TestConceptResult:
    def test_compute_best_empty(self):
        c = ConceptResult(concept_name="test", display_name="Test")
        c.compute_best()
        assert c.best_definition is None
        assert c.best_confidence == 0.0

    def test_compute_best_with_definitions(self):
        c = ConceptResult(
            concept_name="test",
            display_name="Test",
            definitions=[
                ExtractedDefinition(
                    concept_name="test",
                    definition_text="Low confidence def",
                    confidence=0.5,
                ),
                ExtractedDefinition(
                    concept_name="test",
                    definition_text="High confidence def",
                    confidence=0.9,
                ),
                ExtractedDefinition(
                    concept_name="test",
                    definition_text="Medium confidence def",
                    confidence=0.7,
                ),
            ],
        )
        c.compute_best()
        assert c.best_definition == "High confidence def"
        assert c.best_confidence == 0.9


class TestExtractionResult:
    def test_compute_statistics(self):
        result = ExtractionResult(
            project_name="Test",
            sources_processed=2,
            concepts=[
                ConceptResult(
                    concept_name="c1",
                    display_name="C1",
                    definitions=[
                        ExtractedDefinition(concept_name="c1", definition_text="d1", confidence=0.8),
                        ExtractedDefinition(concept_name="c1", definition_text="d2", confidence=0.7),
                    ],
                    examples=[
                        ExtractedExample(concept_name="c1", example_text="e1", confidence=0.6),
                    ],
                    sources=[
                        SourceAttribution(
                            source_file="a.pdf",
                            source_type="standard",
                            authority_score=0.95,
                            section_name="s1",
                        ),
                    ],
                ),
                ConceptResult(
                    concept_name="c2",
                    display_name="C2",
                    definitions=[
                        ExtractedDefinition(concept_name="c2", definition_text="d3", confidence=0.9),
                    ],
                    sources=[
                        SourceAttribution(
                            source_file="b.pdf",
                            source_type="academic",
                            authority_score=0.85,
                            section_name="s2",
                        ),
                    ],
                ),
            ],
        )
        result.compute_statistics()

        assert result.statistics["total_concepts"] == 2
        assert result.statistics["total_definitions"] == 3
        assert result.statistics["total_examples"] == 1
        assert result.statistics["pdfs_processed"] == 2
        assert result.statistics["sections_matched"] == 2

    def test_json_serialization(self):
        result = ExtractionResult(project_name="Test", sources_processed=0)
        data = result.model_dump(mode="json")
        assert data["project_name"] == "Test"
        assert isinstance(data["concepts"], list)
