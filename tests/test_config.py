"""Tests for config.py - YAML loading, validation, and frozen dataclasses."""

from pathlib import Path

import pytest
import yaml

from definition_extractor_cli.config import (
    ConfigError,
    ConceptConfig,
    ExtractionSettings,
    ProjectConfig,
    SourceTypeConfig,
    generate_starter_config,
    load_config,
    validate_config,
)


class TestSourceTypeConfig:
    def test_matches_glob_pattern(self):
        st = SourceTypeConfig(name="standard", authority_score=0.95, patterns=("ISO-*",))
        assert st.matches("ISO-59004.pdf") is True
        assert st.matches("paper-001.pdf") is False

    def test_matches_wildcard(self):
        st = SourceTypeConfig(name="general", authority_score=0.65, patterns=("*",))
        assert st.matches("anything.pdf") is True

    def test_frozen(self):
        st = SourceTypeConfig(name="test", authority_score=0.5, patterns=("*",))
        with pytest.raises(AttributeError):
            st.name = "changed"


class TestConceptConfig:
    def test_frozen(self):
        c = ConceptConfig(
            name="test",
            display_name="Test",
            keywords=("kw1",),
            knowledge_types=("definition",),
        )
        with pytest.raises(AttributeError):
            c.name = "changed"


class TestProjectConfig:
    def test_get_source_type(self, sample_config: ProjectConfig):
        st = sample_config.get_source_type("ISO-59004.pdf")
        assert st is not None
        assert st.name == "standard"
        assert st.authority_score == 0.95

    def test_get_source_type_fallback(self, sample_config: ProjectConfig):
        st = sample_config.get_source_type("random-doc.pdf")
        assert st is not None
        assert st.name == "general"

    def test_get_authority_score(self, sample_config: ProjectConfig):
        assert sample_config.get_authority_score("ISO-59004.pdf") == 0.95
        assert sample_config.get_authority_score("paper-001.pdf") == 0.85
        assert sample_config.get_authority_score("random.pdf") == 0.65

    def test_get_concept(self, sample_config: ProjectConfig):
        c = sample_config.get_concept("concept_one")
        assert c is not None
        assert c.display_name == "Concept One"

    def test_get_concept_not_found(self, sample_config: ProjectConfig):
        assert sample_config.get_concept("nonexistent") is None

    def test_get_all_keywords(self, sample_config: ProjectConfig):
        keywords = sample_config.get_all_keywords()
        assert "concept_one" in keywords
        assert "keyword alpha" in keywords["concept_one"]


class TestLoadConfig:
    def test_load_valid_config(self, sample_config_path: Path):
        config = load_config(sample_config_path)
        assert config.project_name == "Test Project"
        assert len(config.concepts) == 2
        assert len(config.source_types) == 3

    def test_load_missing_file(self, tmp_path: Path):
        with pytest.raises(ConfigError, match="not found"):
            load_config(tmp_path / "nonexistent.yaml")

    def test_load_no_concepts(self, tmp_path: Path):
        config_path = tmp_path / "empty.yaml"
        with open(config_path, "w") as f:
            yaml.dump({"project": {"name": "Test"}, "concepts": []}, f)

        with pytest.raises(ConfigError, match="At least one concept"):
            load_config(config_path)

    def test_default_source_types_added(self, tmp_path: Path):
        config_path = tmp_path / "minimal.yaml"
        data = {
            "project": {"name": "Minimal"},
            "concepts": [
                {"name": "c1", "display_name": "C1", "keywords": ["kw"]},
            ],
        }
        with open(config_path, "w") as f:
            yaml.dump(data, f)

        config = load_config(config_path)
        assert len(config.source_types) >= 1


class TestValidateConfig:
    def test_valid_config(self, sample_config_path: Path):
        issues = validate_config(sample_config_path)
        assert issues == []

    def test_missing_file(self, tmp_path: Path):
        issues = validate_config(tmp_path / "missing.yaml")
        assert len(issues) == 1
        assert "not found" in issues[0]

    def test_missing_project_name(self, tmp_path: Path):
        config_path = tmp_path / "bad.yaml"
        data = {"project": {}, "concepts": [{"name": "c", "display_name": "C", "keywords": ["k"]}]}
        with open(config_path, "w") as f:
            yaml.dump(data, f)

        issues = validate_config(config_path)
        assert any("project.name" in i for i in issues)

    def test_duplicate_concept_names(self, tmp_path: Path):
        config_path = tmp_path / "dup.yaml"
        data = {
            "project": {"name": "Test"},
            "concepts": [
                {"name": "same", "display_name": "A", "keywords": ["k1"]},
                {"name": "same", "display_name": "B", "keywords": ["k2"]},
            ],
        }
        with open(config_path, "w") as f:
            yaml.dump(data, f)

        issues = validate_config(config_path)
        assert any("Duplicate" in i for i in issues)

    def test_invalid_knowledge_type(self, tmp_path: Path):
        config_path = tmp_path / "invalid_kt.yaml"
        data = {
            "project": {"name": "Test"},
            "concepts": [
                {
                    "name": "c",
                    "display_name": "C",
                    "keywords": ["k"],
                    "knowledge_types": ["definition", "metric"],
                },
            ],
        }
        with open(config_path, "w") as f:
            yaml.dump(data, f)

        issues = validate_config(config_path)
        assert any("metric" in i for i in issues)

    def test_empty_concepts(self, tmp_path: Path):
        config_path = tmp_path / "empty.yaml"
        data = {"project": {"name": "Test"}, "concepts": []}
        with open(config_path, "w") as f:
            yaml.dump(data, f)

        issues = validate_config(config_path)
        assert any("At least one concept" in i for i in issues)


class TestGenerateStarterConfig:
    def test_generates_valid_yaml(self):
        config_str = generate_starter_config()
        data = yaml.safe_load(config_str)
        assert data["project"]["name"] == "My Knowledge Extraction"
        assert len(data["concepts"]) >= 2

    def test_generated_config_validates(self, tmp_path: Path):
        config_path = tmp_path / "generated.yaml"
        config_path.write_text(generate_starter_config())
        issues = validate_config(config_path)
        assert issues == []
