"""
Knowledge Extractor for Definition Extractor CLI.

Uses BAML functions to extract structured definitions and examples
from matched sections. Concept hints come from the YAML config.
"""

import logging
from typing import Optional

from .config import ProjectConfig
from .models import (
    ExtractedDefinition,
    ExtractedExample,
    SourceAttribution,
    ConceptResult,
)

logger = logging.getLogger(__name__)

# Lazy import for BAML client
_baml_client = None


def _get_baml_client():
    """Lazy load the BAML client."""
    global _baml_client
    if _baml_client is None:
        from .baml_client.baml_client import b

        _baml_client = b
        logger.info("BAML client loaded")
    return _baml_client


class DefinitionExtractor:
    """
    Extract definitions and examples from matched sections using BAML + Gemini.

    Passes concept hints from YAML config to the LLM so it can assign
    extracted items to the correct concepts.
    """

    def __init__(self, config: ProjectConfig):
        """
        Initialize extractor.

        Args:
            config: Project configuration with concept definitions.
        """
        self.config = config
        self.min_confidence = config.settings.min_confidence
        self.concept_hints = [
            f"{c.name} ({c.display_name}): {', '.join(c.keywords)}"
            for c in config.concepts
        ]
        self.baml = _get_baml_client()

    def extract_from_matches(
        self,
        matches: dict[str, list[dict]],
        filename: str,
    ) -> dict[str, ConceptResult]:
        """
        Extract knowledge from all matched sections for a single PDF.

        Args:
            matches: Output from SectionMatcher.match_all()
                     {concept_name: [{section_name, chunks, knowledge_type, similarity}]}
            filename: Source PDF filename for attribution.

        Returns:
            Dict of {concept_name: ConceptResult}
        """
        source_info = self._get_source_info(filename)
        authority_score = source_info["authority_score"]
        source_type = source_info["source_type"]
        max_sections = self.config.settings.max_sections_per_concept

        results: dict[str, ConceptResult] = {}

        for concept in self.config.concepts:
            concept_matches = matches.get(concept.name, [])
            if not concept_matches:
                continue

            concept_result = results.get(concept.name)
            if concept_result is None:
                concept_result = ConceptResult(
                    concept_name=concept.name,
                    display_name=concept.display_name,
                )
                results[concept.name] = concept_result

            sorted_matches = sorted(
                concept_matches, key=lambda m: m["similarity"], reverse=True
            )[:max_sections]

            for match in sorted_matches:
                section_name = match["section_name"]
                chunks = match["chunks"]
                knowledge_type = match["knowledge_type"]

                section_text = "\n\n".join(c.get("text", "") for c in chunks)
                if len(section_text) < 50:
                    continue

                page_numbers = sorted(
                    {p for c in chunks for p in c.get("pages", [])}
                )

                source_attr = SourceAttribution(
                    source_file=filename,
                    source_type=source_type,
                    authority_score=authority_score,
                    section_name=section_name,
                    page_numbers=page_numbers,
                )
                concept_result.sources.append(source_attr)

                if knowledge_type == "definition":
                    defs = self._extract_definitions(
                        section_text, section_name, filename, source_type, authority_score
                    )
                    concept_result.definitions.extend(defs)

                elif knowledge_type == "example":
                    examples = self._extract_examples(
                        section_text, section_name, filename, source_type, authority_score
                    )
                    concept_result.examples.extend(examples)

        for concept_result in results.values():
            concept_result.compute_best()

        return results

    def _extract_definitions(
        self,
        section_text: str,
        section_name: str,
        filename: str,
        source_type: str,
        authority_score: float,
    ) -> list[ExtractedDefinition]:
        """Extract definitions from a section using BAML."""
        try:
            result = self.baml.ExtractDefinitions(
                section_text=section_text,
                section_name=section_name,
                source_file=filename,
                source_type=source_type,
                concept_hints=self.concept_hints,
            )

            definitions: list[ExtractedDefinition] = []
            for d in result.definitions:
                final_confidence = d.confidence * authority_score
                if final_confidence >= self.min_confidence:
                    definitions.append(
                        ExtractedDefinition(
                            concept_name=d.concept_name,
                            definition_text=d.definition_text,
                            key_elements=d.key_elements,
                            source_quote=d.source_quote,
                            confidence=round(final_confidence, 3),
                        )
                    )

            logger.debug(f"Extracted {len(definitions)} definitions from {section_name}")
            return definitions

        except Exception as e:
            logger.error(f"Definition extraction failed for {section_name}: {e}")
            return []

    def _extract_examples(
        self,
        section_text: str,
        section_name: str,
        filename: str,
        source_type: str,
        authority_score: float,
    ) -> list[ExtractedExample]:
        """Extract examples from a section using BAML."""
        try:
            result = self.baml.ExtractExamples(
                section_text=section_text,
                section_name=section_name,
                source_file=filename,
                source_type=source_type,
                concept_hints=self.concept_hints,
            )

            examples: list[ExtractedExample] = []
            for e in result.examples:
                final_confidence = e.confidence * authority_score
                if final_confidence >= self.min_confidence:
                    examples.append(
                        ExtractedExample(
                            concept_name=e.concept_name,
                            example_text=e.example_text,
                            source_quote=e.source_quote,
                            confidence=round(final_confidence, 3),
                        )
                    )

            logger.debug(f"Extracted {len(examples)} examples from {section_name}")
            return examples

        except Exception as e:
            logger.error(f"Example extraction failed for {section_name}: {e}")
            return []

    def _get_source_info(self, filename: str) -> dict:
        """Get source type and authority score for a filename."""
        source_type_config = self.config.get_source_type(filename)
        if source_type_config:
            return {
                "source_type": source_type_config.name,
                "authority_score": source_type_config.authority_score,
            }
        return {"source_type": "unknown", "authority_score": 0.5}
