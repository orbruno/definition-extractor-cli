"""Tests for matcher.py - Semantic section matching.

These tests require sentence-transformers to be installed.
They test the actual embedding model behavior.
"""

import pytest

from definition_extractor_cli.config import ProjectConfig
from definition_extractor_cli.matcher import SectionMatcher, _cosine_similarity
from definition_extractor_cli.models import KnowledgeType

import numpy as np


class TestCosineSimilarity:
    def test_identical_vectors(self):
        vec = np.array([1.0, 2.0, 3.0])
        result = _cosine_similarity(vec, vec.reshape(1, -1))
        assert pytest.approx(result[0], abs=0.01) == 1.0

    def test_orthogonal_vectors(self):
        v1 = np.array([1.0, 0.0])
        v2 = np.array([0.0, 1.0]).reshape(1, -1)
        result = _cosine_similarity(v1, v2)
        assert pytest.approx(result[0], abs=0.01) == 0.0

    def test_batch_similarity(self):
        vec1 = np.array([1.0, 0.0, 0.0])
        vec2 = np.array([
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0],
            [0.5, 0.5, 0.0],
        ])
        result = _cosine_similarity(vec1, vec2)
        assert len(result) == 3
        assert pytest.approx(result[0], abs=0.01) == 1.0
        assert pytest.approx(result[1], abs=0.01) == 0.0


@pytest.mark.slow
class TestSectionMatcher:
    """Tests that require loading the embedding model (slow)."""

    @pytest.fixture(autouse=True)
    def _setup_matcher(self, sample_config: ProjectConfig):
        self.matcher = SectionMatcher(sample_config)

    def test_knowledge_type_embeddings_computed(self):
        assert len(self.matcher.knowledge_type_embeddings) == len(KnowledgeType)

    def test_concept_embeddings_computed(self):
        assert "concept_one" in self.matcher.concept_embeddings
        assert "concept_two" in self.matcher.concept_embeddings

    def test_definition_sections_match(self, sample_sections):
        matches = self.matcher.match_sections_to_knowledge_types(sample_sections)
        definition_matches = matches[KnowledgeType.DEFINITION]

        matched_names = [m[0] for m in definition_matches]
        assert "Terms and Definitions" in matched_names

    def test_example_sections_match(self, sample_sections):
        matches = self.matcher.match_sections_to_knowledge_types(sample_sections)
        example_matches = matches[KnowledgeType.EXAMPLE]

        matched_names = [m[0] for m in example_matches]
        assert "Case Studies and Examples" in matched_names

    def test_threshold_filtering(self, sample_sections):
        matches_low = self.matcher.match_sections_to_knowledge_types(
            sample_sections, similarity_threshold=0.1
        )
        matches_high = self.matcher.match_sections_to_knowledge_types(
            sample_sections, similarity_threshold=0.9
        )

        total_low = sum(len(m) for m in matches_low.values())
        total_high = sum(len(m) for m in matches_high.values())
        assert total_low >= total_high

    def test_match_all_returns_concepts(self, sample_sections):
        combined = self.matcher.match_all(sample_sections)
        assert "concept_one" in combined
        assert "concept_two" in combined

    def test_empty_sections(self):
        matches = self.matcher.match_sections_to_knowledge_types({})
        for kt_matches in matches.values():
            assert kt_matches == []

    def test_match_summary(self, sample_sections):
        kt_matches = self.matcher.match_sections_to_knowledge_types(sample_sections)
        summary = self.matcher.get_match_summary(kt_matches)
        assert "knowledge_types" in summary
        assert "total_knowledge_matches" in summary
