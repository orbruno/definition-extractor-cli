"""Tests for main.py - CLI commands."""

from pathlib import Path

import yaml
from click.testing import CliRunner

from definition_extractor_cli.main import cli


@pytest.fixture
def runner():
    return CliRunner()


import pytest


class TestInitCommand:
    def test_generates_yaml(self, runner: CliRunner):
        result = runner.invoke(cli, ["init"])
        assert result.exit_code == 0

        data = yaml.safe_load(result.output)
        assert "project" in data
        assert "concepts" in data
        assert len(data["concepts"]) >= 2


class TestValidateCommand:
    def test_valid_config(self, runner: CliRunner, sample_config_path: Path):
        result = runner.invoke(cli, ["validate", str(sample_config_path)])
        assert result.exit_code == 0
        assert "valid" in result.output.lower()

    def test_missing_config(self, runner: CliRunner, tmp_path: Path):
        result = runner.invoke(cli, ["validate", str(tmp_path / "missing.yaml")])
        assert result.exit_code == 1
        assert "not found" in result.output.lower() or "issue" in result.output.lower()

    def test_invalid_config(self, runner: CliRunner, tmp_path: Path):
        bad_path = tmp_path / "bad.yaml"
        with open(bad_path, "w") as f:
            yaml.dump({"project": {}, "concepts": []}, f)

        result = runner.invoke(cli, ["validate", str(bad_path)])
        assert result.exit_code == 1


class TestExtractCommand:
    def test_missing_config_flag(self, runner: CliRunner, tmp_path: Path):
        pdf_dir = tmp_path / "pdfs"
        pdf_dir.mkdir()

        result = runner.invoke(cli, ["extract", str(pdf_dir)])
        assert result.exit_code != 0

    def test_missing_pdf_dir(self, runner: CliRunner, sample_config_path: Path):
        result = runner.invoke(
            cli, ["extract", "/nonexistent/dir", "-c", str(sample_config_path)]
        )
        assert result.exit_code != 0
