"""
Semantic Section Matcher for Definition Extractor CLI.

Matches document sections to knowledge types and concepts using
sentence-transformer embeddings. All concept keywords come from
the YAML config, making this fully domain-agnostic.
"""

import logging
from typing import Any, Optional

import numpy as np

from .config import ProjectConfig
from .models import KnowledgeType

logger = logging.getLogger(__name__)

MODEL_NAME = "paraphrase-multilingual-mpnet-base-v2"


# Built-in knowledge type descriptions (domain-agnostic, multilingual)
KNOWLEDGE_TYPE_DESCRIPTIONS: dict[KnowledgeType, list[str]] = {
    KnowledgeType.DEFINITION: [
        "definition",
        "terminology",
        "terms",
        "concepts",
        "meaning",
        "what is",
        "refers to",
        "defined as",
        "means",
        "describes",
        "Definitionen",
        "Terminologie",
        "Begriffe",
        "definiciones",
        "terminologia",
        "conceptos",
    ],
    KnowledgeType.EXAMPLE: [
        "example",
        "case study",
        "instance",
        "illustration",
        "application",
        "such as",
        "for example",
        "e.g.",
        "for instance",
        "demonstrates",
        "Beispiele",
        "Fallstudie",
        "Anwendung",
        "ejemplos",
        "estudio de caso",
        "aplicacion",
    ],
}


class SectionMatcher:
    """
    Match document sections to knowledge types and concepts.

    Two-stage matching:
    1. Section -> Knowledge Type (definition, example)
    2. Section -> Concept (from config keywords)
    """

    def __init__(self, config: ProjectConfig, model: Any = None):
        """
        Initialize matcher with concept keywords from config.

        Args:
            config: Project configuration with concept definitions.
            model: Optional pre-loaded SentenceTransformer model (for testing/DI).
        """
        self.config = config
        self.model = model or self._load_model()

        logger.info("Pre-computing knowledge type embeddings...")
        self.knowledge_type_embeddings = self._compute_knowledge_embeddings()

        logger.info("Pre-computing concept embeddings from config...")
        self.concept_embeddings = self._compute_concept_embeddings()
        logger.info(
            f"Pre-computed embeddings for {len(self.concept_embeddings)} concepts"
        )

    @staticmethod
    def _load_model():
        """Lazy-load the SentenceTransformer embedding model."""
        from sentence_transformers import SentenceTransformer

        logger.debug(f"Loading embedding model: {MODEL_NAME}")
        model = SentenceTransformer(MODEL_NAME)
        logger.debug("Model loaded successfully")
        return model

    def _compute_knowledge_embeddings(self) -> dict[KnowledgeType, np.ndarray]:
        """Pre-compute embeddings for knowledge type descriptions."""
        embeddings: dict[KnowledgeType, np.ndarray] = {}
        for knowledge_type, descriptions in KNOWLEDGE_TYPE_DESCRIPTIONS.items():
            combined = " | ".join(descriptions)
            embeddings[knowledge_type] = self.model.encode(
                combined, convert_to_numpy=True
            )
        return embeddings

    def _compute_concept_embeddings(self) -> dict[str, np.ndarray]:
        """Pre-compute embeddings for concept keywords from config."""
        embeddings: dict[str, np.ndarray] = {}
        for concept in self.config.concepts:
            combined = " | ".join(concept.keywords)
            embeddings[concept.name] = self.model.encode(
                combined, convert_to_numpy=True
            )
        return embeddings

    def match_sections_to_knowledge_types(
        self,
        sections: dict[str, list[dict]],
        similarity_threshold: float = 0.35,
    ) -> dict[KnowledgeType, list[tuple[str, list[dict], float]]]:
        """
        Match sections to knowledge types.

        Args:
            sections: Dict of {section_name: [chunks]}
            similarity_threshold: Minimum cosine similarity (0-1)

        Returns:
            Dict of {KnowledgeType: [(section_name, chunks, similarity)]}
        """
        section_names = list(sections.keys())
        if not section_names:
            return {kt: [] for kt in KnowledgeType}

        section_embeddings = self.model.encode(section_names, convert_to_numpy=True)
        matches: dict[KnowledgeType, list[tuple[str, list[dict], float]]] = {
            kt: [] for kt in KnowledgeType
        }

        for kt, kt_embedding in self.knowledge_type_embeddings.items():
            similarities = _cosine_similarity(kt_embedding, section_embeddings)

            for i, sim in enumerate(similarities):
                if sim >= similarity_threshold:
                    name = section_names[i]
                    matches[kt].append((name, sections[name], float(sim)))

            matches[kt].sort(key=lambda x: x[2], reverse=True)

        return matches

    def match_sections_to_concepts(
        self,
        sections: dict[str, list[dict]],
        similarity_threshold: float = 0.40,
    ) -> dict[str, list[tuple[str, list[dict], float]]]:
        """
        Match sections to concepts from config.

        Args:
            sections: Dict of {section_name: [chunks]}
            similarity_threshold: Minimum cosine similarity

        Returns:
            Dict of {concept_name: [(section_name, chunks, similarity)]}
        """
        section_names = list(sections.keys())
        if not section_names:
            return {c.name: [] for c in self.config.concepts}

        section_embeddings = self.model.encode(section_names, convert_to_numpy=True)
        matches: dict[str, list[tuple[str, list[dict], float]]] = {
            c.name: [] for c in self.config.concepts
        }

        for concept_name, concept_embedding in self.concept_embeddings.items():
            similarities = _cosine_similarity(concept_embedding, section_embeddings)

            for i, sim in enumerate(similarities):
                if sim >= similarity_threshold:
                    name = section_names[i]
                    matches[concept_name].append(
                        (name, sections[name], float(sim))
                    )

            matches[concept_name].sort(key=lambda x: x[2], reverse=True)

        return matches

    def match_all(
        self,
        sections: dict[str, list[dict]],
        knowledge_threshold: float = 0.35,
        concept_threshold: float = 0.40,
    ) -> dict[str, list[dict[str, Any]]]:
        """
        Combined matching: find which sections are relevant for each concept+type pair.

        Returns:
            Dict of {concept_name: [{section_name, chunks, knowledge_type, similarity}]}
        """
        kt_matches = self.match_sections_to_knowledge_types(
            sections, knowledge_threshold
        )
        concept_matches = self.match_sections_to_concepts(
            sections, concept_threshold
        )

        combined: dict[str, list[dict]] = {c.name: [] for c in self.config.concepts}

        for concept in self.config.concepts:
            concept_sections = {
                m[0] for m in concept_matches.get(concept.name, [])
            }

            for kt_str in concept.knowledge_types:
                try:
                    kt = KnowledgeType(kt_str)
                except ValueError:
                    continue

                for section_name, chunks, sim in kt_matches.get(kt, []):
                    if section_name in concept_sections:
                        combined[concept.name].append({
                            "section_name": section_name,
                            "chunks": chunks,
                            "knowledge_type": kt.value,
                            "similarity": sim,
                        })

            # If no intersection, fall back to concept matches alone
            if not combined[concept.name]:
                for section_name, chunks, sim in concept_matches.get(concept.name, []):
                    combined[concept.name].append({
                        "section_name": section_name,
                        "chunks": chunks,
                        "knowledge_type": "definition",
                        "similarity": sim,
                    })

        return combined

    def get_match_summary(
        self,
        knowledge_matches: dict[KnowledgeType, list[tuple[str, list[dict], float]]],
        concept_matches: Optional[dict[str, list[tuple[str, list[dict], float]]]] = None,
    ) -> dict:
        """Get summary statistics of matching results."""
        summary = {
            "knowledge_types": {
                kt.value: len(matches)
                for kt, matches in knowledge_matches.items()
            },
            "total_knowledge_matches": sum(
                len(m) for m in knowledge_matches.values()
            ),
        }

        if concept_matches:
            summary["concepts"] = {
                name: len(matches) for name, matches in concept_matches.items()
            }
            summary["total_concept_matches"] = sum(
                len(m) for m in concept_matches.values()
            )

        return summary


def _cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> np.ndarray:
    """Compute cosine similarity between a vector and a matrix of vectors."""
    if vec2.ndim == 1:
        vec2 = vec2.reshape(1, -1)

    vec1_norm = vec1 / np.linalg.norm(vec1)
    vec2_norm = vec2 / np.linalg.norm(vec2, axis=1, keepdims=True)

    return np.dot(vec2_norm, vec1_norm)
