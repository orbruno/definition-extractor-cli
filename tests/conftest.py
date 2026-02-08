"""Shared fixtures for definition-extractor-cli tests."""

from pathlib import Path

import pytest
import yaml


SAMPLE_CONFIG = {
    "project": {
        "name": "Test Project",
        "description": "Test extraction project",
    },
    "settings": {
        "min_confidence": 0.5,
        "max_sections_per_concept": 5,
        "output_dir": "./test-output",
    },
    "source_types": [
        {"name": "standard", "authority_score": 0.95, "patterns": ["ISO-*", "standard-*"]},
        {"name": "academic", "authority_score": 0.85, "patterns": ["paper-*"]},
        {"name": "general", "authority_score": 0.65, "patterns": ["*"]},
    ],
    "concepts": [
        {
            "name": "concept_one",
            "display_name": "Concept One",
            "keywords": ["keyword alpha", "keyword beta"],
            "knowledge_types": ["definition", "example"],
        },
        {
            "name": "concept_two",
            "display_name": "Concept Two",
            "keywords": ["other keyword"],
            "knowledge_types": ["definition"],
        },
    ],
}


@pytest.fixture
def sample_config_path(tmp_path: Path) -> Path:
    """Write sample config YAML to a temp file and return its path."""
    config_path = tmp_path / "config.yaml"
    with open(config_path, "w") as f:
        yaml.dump(SAMPLE_CONFIG, f)
    return config_path


@pytest.fixture
def sample_config():
    """Return a loaded ProjectConfig from sample data."""
    from definition_extractor_cli.config import _parse_config

    return _parse_config(SAMPLE_CONFIG)


@pytest.fixture
def sample_sections() -> dict[str, list[dict]]:
    """Return sample document sections for testing matching."""
    return {
        "Terms and Definitions": [
            {
                "text": "Concept One is defined as the process of alpha transformation.",
                "pages": [3, 4],
                "headings": ["Terms and Definitions"],
            },
            {
                "text": "Concept Two refers to other keyword operations.",
                "pages": [5],
                "headings": ["Terms and Definitions"],
            },
        ],
        "Case Studies and Examples": [
            {
                "text": "In 2023, Company X implemented keyword alpha successfully.",
                "pages": [10, 11],
                "headings": ["Case Studies and Examples"],
            },
        ],
        "Introduction": [
            {
                "text": "This document provides an overview of the domain.",
                "pages": [1],
                "headings": ["Introduction"],
            },
        ],
        "Bibliography": [
            {
                "text": "ISO 12345:2020 - Standard reference",
                "pages": [25],
                "headings": ["Bibliography"],
            },
        ],
    }
