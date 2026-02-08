"""
Configuration loader for Definition Extractor CLI.

Loads extraction settings and concept definitions from a YAML config file.
All domain knowledge comes from the config - the tool itself is domain-agnostic.
"""

import logging
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path
from typing import List, Optional

import yaml

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SourceTypeConfig:
    """Configuration for a source type with authority scoring."""

    name: str
    authority_score: float
    patterns: tuple[str, ...]

    def matches(self, filename: str) -> bool:
        """Check if a filename matches any of this source type's patterns."""
        return any(fnmatch(filename, p) for p in self.patterns)


@dataclass(frozen=True)
class ConceptConfig:
    """Configuration for a single concept to extract."""

    name: str
    display_name: str
    keywords: tuple[str, ...]
    knowledge_types: tuple[str, ...]


@dataclass(frozen=True)
class ExtractionSettings:
    """Global extraction settings."""

    min_confidence: float = 0.5
    max_sections_per_concept: int = 5
    output_dir: str = "./output"


@dataclass(frozen=True)
class ProjectConfig:
    """Complete project configuration loaded from YAML."""

    project_name: str
    project_description: str
    settings: ExtractionSettings
    source_types: tuple[SourceTypeConfig, ...]
    concepts: tuple[ConceptConfig, ...]

    def get_source_type(self, filename: str) -> Optional[SourceTypeConfig]:
        """Determine source type for a filename by matching patterns in order."""
        for source_type in self.source_types:
            if source_type.matches(filename):
                return source_type
        return None

    def get_authority_score(self, filename: str) -> float:
        """Get authority score for a filename based on source type patterns."""
        source_type = self.get_source_type(filename)
        return source_type.authority_score if source_type else 0.5

    def get_concept(self, name: str) -> Optional[ConceptConfig]:
        """Get concept by name."""
        for concept in self.concepts:
            if concept.name == name:
                return concept
        return None

    def get_all_keywords(self) -> dict[str, tuple[str, ...]]:
        """Get all keywords grouped by concept name."""
        return {c.name: c.keywords for c in self.concepts}


class ConfigError(Exception):
    """Raised when configuration is invalid."""


def load_config(config_path: Path) -> ProjectConfig:
    """
    Load and validate a YAML configuration file.

    Args:
        config_path: Path to the YAML config file.

    Returns:
        Validated ProjectConfig.

    Raises:
        ConfigError: If the config file is missing or invalid.
    """
    if not config_path.exists():
        raise ConfigError(f"Config file not found: {config_path}")

    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not isinstance(data, dict):
        raise ConfigError("Config file must be a YAML mapping")

    return _parse_config(data)


def validate_config(config_path: Path) -> list[str]:
    """
    Validate a config file and return a list of issues.

    Returns:
        Empty list if valid, otherwise list of error messages.
    """
    issues: list[str] = []

    if not config_path.exists():
        return [f"Config file not found: {config_path}"]

    with open(config_path, "r", encoding="utf-8") as f:
        try:
            data = yaml.safe_load(f)
        except yaml.YAMLError as e:
            return [f"YAML parse error: {e}"]

    if not isinstance(data, dict):
        return ["Config must be a YAML mapping"]

    project = data.get("project", {})
    if not project.get("name"):
        issues.append("project.name is required")

    settings = data.get("settings", {})
    min_conf = settings.get("min_confidence", 0.5)
    if not isinstance(min_conf, (int, float)) or not (0.0 <= min_conf <= 1.0):
        issues.append("settings.min_confidence must be a float between 0.0 and 1.0")

    source_types = data.get("source_types", [])
    if not isinstance(source_types, list):
        issues.append("source_types must be a list")
    else:
        for i, st in enumerate(source_types):
            if not st.get("name"):
                issues.append(f"source_types[{i}].name is required")
            score = st.get("authority_score", 0.5)
            if not isinstance(score, (int, float)) or not (0.0 <= score <= 1.0):
                issues.append(f"source_types[{i}].authority_score must be 0.0-1.0")
            if not st.get("patterns"):
                issues.append(f"source_types[{i}].patterns is required")

    concepts = data.get("concepts", [])
    if not isinstance(concepts, list):
        issues.append("concepts must be a list")
    elif not concepts:
        issues.append("At least one concept is required")
    else:
        names_seen: set[str] = set()
        for i, c in enumerate(concepts):
            name = c.get("name", "")
            if not name:
                issues.append(f"concepts[{i}].name is required")
            elif name in names_seen:
                issues.append(f"Duplicate concept name: {name}")
            names_seen.add(name)

            if not c.get("display_name"):
                issues.append(f"concepts[{i}].display_name is required")
            if not c.get("keywords"):
                issues.append(f"concepts[{i}].keywords is required (at least one keyword)")

            knowledge_types = c.get("knowledge_types", [])
            valid_types = {"definition", "example"}
            for kt in knowledge_types:
                if kt not in valid_types:
                    issues.append(f"concepts[{i}].knowledge_types contains invalid type '{kt}' (valid: {valid_types})")

    return issues


def generate_starter_config() -> str:
    """Generate a starter YAML configuration."""
    return """\
project:
  name: "My Knowledge Extraction"
  description: "Extract definitions from domain-specific PDFs"

settings:
  min_confidence: 0.5
  max_sections_per_concept: 5
  output_dir: "./output"

source_types:
  - name: standard
    authority_score: 0.95
    patterns: ["ISO-*", "standard-*"]
  - name: academic
    authority_score: 0.85
    patterns: ["paper-*", "journal-*"]
  - name: general
    authority_score: 0.65
    patterns: ["*"]

concepts:
  - name: concept_one
    display_name: "Concept One"
    keywords: ["keyword 1", "keyword 2", "keyword 3"]
    knowledge_types: [definition, example]
  - name: concept_two
    display_name: "Concept Two"
    keywords: ["other keyword", "another keyword"]
    knowledge_types: [definition]
"""


def _parse_config(data: dict) -> ProjectConfig:
    """Parse raw YAML data into a ProjectConfig."""
    project = data.get("project", {})
    project_name = project.get("name", "Untitled")
    project_description = project.get("description", "")

    raw_settings = data.get("settings", {})
    settings = ExtractionSettings(
        min_confidence=raw_settings.get("min_confidence", 0.5),
        max_sections_per_concept=raw_settings.get("max_sections_per_concept", 5),
        output_dir=raw_settings.get("output_dir", "./output"),
    )

    source_types: list[SourceTypeConfig] = []
    for st in data.get("source_types", []):
        source_types.append(
            SourceTypeConfig(
                name=st["name"],
                authority_score=st.get("authority_score", 0.5),
                patterns=tuple(st.get("patterns", ["*"])),
            )
        )
    if not source_types:
        source_types.append(
            SourceTypeConfig(name="general", authority_score=0.65, patterns=("*",))
        )

    concepts: list[ConceptConfig] = []
    for c in data.get("concepts", []):
        concepts.append(
            ConceptConfig(
                name=c["name"],
                display_name=c.get("display_name", c["name"]),
                keywords=tuple(c.get("keywords", [])),
                knowledge_types=tuple(c.get("knowledge_types", ["definition"])),
            )
        )

    if not concepts:
        raise ConfigError("At least one concept must be defined in the config")

    return ProjectConfig(
        project_name=project_name,
        project_description=project_description,
        settings=settings,
        source_types=tuple(source_types),
        concepts=tuple(concepts),
    )
