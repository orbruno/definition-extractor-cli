"""Tests for extractor.py - BAML-based extraction.

These tests mock the BAML client since they shouldn't call the actual LLM.
"""

from unittest.mock import MagicMock

import pytest

from definition_extractor_cli.config import ProjectConfig
from definition_extractor_cli.extractor import DefinitionExtractor


@pytest.fixture
def mock_baml_client():
    """Mock BAML client for DI."""
    return MagicMock()


@pytest.fixture
def mock_baml_def_result():
    """Mock BAML definition extraction result."""
    mock_def = MagicMock()
    mock_def.concept_name = "concept_one"
    mock_def.definition_text = "Concept One is the process of alpha transformation."
    mock_def.key_elements = ["alpha", "transformation"]
    mock_def.source_quote = "defined as the process of alpha transformation"
    mock_def.confidence = 0.9

    mock_result = MagicMock()
    mock_result.definitions = [mock_def]
    mock_result.section_relevance = 0.85
    return mock_result


@pytest.fixture
def mock_baml_example_result():
    """Mock BAML example extraction result."""
    mock_ex = MagicMock()
    mock_ex.concept_name = "concept_one"
    mock_ex.example_text = "Company X applied concept one in 2023."
    mock_ex.source_quote = "Company X applied concept one"
    mock_ex.confidence = 0.8

    mock_result = MagicMock()
    mock_result.examples = [mock_ex]
    mock_result.section_relevance = 0.75
    return mock_result


class TestDefinitionExtractor:
    def test_extract_definitions(
        self, sample_config: ProjectConfig, mock_baml_client, mock_baml_def_result
    ):
        mock_baml_client.ExtractDefinitions.return_value = mock_baml_def_result

        extractor = DefinitionExtractor(sample_config, baml_client=mock_baml_client)

        defs = extractor._extract_definitions(
            section_text="Concept One is defined as the process of alpha transformation.",
            section_name="Terms and Definitions",
            filename="ISO-59004.pdf",
            source_type="standard",
            authority_score=0.95,
        )

        assert len(defs) == 1
        assert defs[0].concept_name == "concept_one"
        assert defs[0].confidence == pytest.approx(0.9 * 0.95, abs=0.001)

    def test_extract_examples(
        self, sample_config: ProjectConfig, mock_baml_client, mock_baml_example_result
    ):
        mock_baml_client.ExtractExamples.return_value = mock_baml_example_result

        extractor = DefinitionExtractor(sample_config, baml_client=mock_baml_client)

        examples = extractor._extract_examples(
            section_text="Company X applied concept one in 2023.",
            section_name="Case Studies",
            filename="paper-001.pdf",
            source_type="academic",
            authority_score=0.85,
        )

        assert len(examples) == 1
        assert examples[0].concept_name == "concept_one"
        assert examples[0].confidence == pytest.approx(0.8 * 0.85, abs=0.001)

    def test_confidence_filtering(
        self, sample_config: ProjectConfig, mock_baml_client
    ):
        """Items below min_confidence should be filtered out."""
        mock_def = MagicMock()
        mock_def.concept_name = "concept_one"
        mock_def.definition_text = "Low confidence"
        mock_def.key_elements = []
        mock_def.source_quote = None
        mock_def.confidence = 0.3  # 0.3 * 0.65 = 0.195 < 0.5

        mock_result = MagicMock()
        mock_result.definitions = [mock_def]

        mock_baml_client.ExtractDefinitions.return_value = mock_result

        extractor = DefinitionExtractor(sample_config, baml_client=mock_baml_client)

        defs = extractor._extract_definitions(
            section_text="Low quality content",
            section_name="Section",
            filename="random.pdf",
            source_type="general",
            authority_score=0.65,
        )

        assert len(defs) == 0

    def test_extract_from_matches(
        self,
        sample_config: ProjectConfig,
        mock_baml_client,
        mock_baml_def_result,
    ):
        mock_baml_client.ExtractDefinitions.return_value = mock_baml_def_result

        extractor = DefinitionExtractor(sample_config, baml_client=mock_baml_client)

        matches = {
            "concept_one": [
                {
                    "section_name": "Terms and Definitions",
                    "chunks": [
                        {"text": "Concept One is defined as the process of alpha transformation.", "pages": [3]},
                    ],
                    "knowledge_type": "definition",
                    "similarity": 0.85,
                },
            ],
            "concept_two": [],
        }

        results = extractor.extract_from_matches(matches, "ISO-59004.pdf")

        assert "concept_one" in results
        assert len(results["concept_one"].definitions) == 1
        assert results["concept_one"].best_definition is not None

    def test_baml_error_handled(self, sample_config: ProjectConfig, mock_baml_client):
        """BAML errors should be caught, not crash the extractor."""
        mock_baml_client.ExtractDefinitions.side_effect = RuntimeError("API error")

        extractor = DefinitionExtractor(sample_config, baml_client=mock_baml_client)

        defs = extractor._extract_definitions(
            section_text="Some text",
            section_name="Section",
            filename="test.pdf",
            source_type="general",
            authority_score=0.65,
        )

        assert defs == []
