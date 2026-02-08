# Definition Extractor CLI

Domain-agnostic CLI tool for extracting structured definitions from PDFs using semantic matching and LLM-based extraction (BAML + Gemini).

## Quick Start

```bash
cd definition-extractor-cli
uv sync

# Generate a starter config
defextract init > config.yaml

# Validate your config
defextract validate config.yaml

# Dry run (no LLM calls - verify matching works)
defextract extract ./pdfs -c config.yaml --dry-run -v

# Full extraction
export GOOGLE_API_KEY="your-key-here"
defextract extract ./pdfs -c config.yaml -o ./results
```

## How It Works

1. **Configure**: Define concepts, keywords, and source types in a YAML config
2. **Process**: PDFs are converted to structured text via Docling
3. **Match**: Sections are matched to concepts using semantic embeddings
4. **Extract**: BAML + Gemini extracts definitions and examples from matched sections
5. **Output**: Results saved as a single JSON file with confidence scores

## Config Format

```yaml
project:
  name: "My Extraction Project"
  description: "What this extraction is about"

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
    patterns: ["paper-*"]
  - name: general
    authority_score: 0.65
    patterns: ["*"]

concepts:
  - name: my_concept
    display_name: "My Concept"
    keywords: ["keyword 1", "keyword 2"]
    knowledge_types: [definition, example]
```

## Requirements

- Python 3.11+
- `GOOGLE_API_KEY` environment variable (for Gemini; not needed with `--dry-run`)
- BAML client generated from `baml_src/` schemas

## BAML Setup

After installing, generate the BAML client:

```bash
uv run baml-cli generate --from definition_extractor_cli/baml_src
```

## Output

Results are written to `extraction_results.json`:

```json
{
  "project_name": "My Project",
  "extracted_at": "2026-02-08T15:30:00",
  "sources_processed": 3,
  "concepts": [
    {
      "concept_name": "my_concept",
      "display_name": "My Concept",
      "definitions": [...],
      "examples": [...],
      "sources": [...],
      "best_definition": "...",
      "best_confidence": 0.855
    }
  ],
  "statistics": {
    "total_concepts": 2,
    "total_definitions": 5,
    "total_examples": 3,
    "pdfs_processed": 3,
    "sections_matched": 12
  }
}
```

## Extracted from

Originally extracted from the Sitra/CSCP Circular Economy knowledge extraction pipeline and generalized to be domain-agnostic.
