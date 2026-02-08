# Definition Extractor CLI - Specification

## Intent

A domain-agnostic CLI tool that extracts structured definitions and examples from PDF documents using semantic matching and LLM-based extraction (BAML + Gemini). All domain knowledge comes from a user-provided YAML config file.

## Success Criteria

1. User provides a YAML config (concepts, keywords, source types) and a directory of PDFs
2. Tool processes PDFs via Docling, matches sections semantically, and extracts definitions
3. Output is a single JSON file with structured definitions, examples, source citations, and confidence scores
4. `--dry-run` mode allows verifying matching without LLM calls
5. Tool works for any domain - not hardcoded to any specific topic

## Architecture

```
YAML Config → PDFProcessor (Docling) → SectionMatcher (embeddings) → DefinitionExtractor (BAML/Gemini) → JSON Output
```

### Pipeline Stages

1. **Config Loading** (`config.py`): Parse YAML, validate, create frozen dataclasses
2. **PDF Processing** (`processor.py`): Docling conversion, section grouping, caching
3. **Semantic Matching** (`matcher.py`): Embed sections and concepts, compute similarity
4. **LLM Extraction** (`extractor.py`): BAML calls with concept hints from config
5. **Output** (`persistence.py`): Single JSON file with all results

### Key Design Decisions

- **Config-driven concepts**: No hardcoded domain knowledge. Concept hints passed to LLM at runtime.
- **Source type patterns**: `fnmatch` patterns in config determine authority scores (no SourceManager).
- **Lean knowledge types**: v1 supports `definition` + `example` only.
- **Single JSON output**: One file per run (not per-concept).
- **Stateless runs**: Each run processes all PDFs fresh (caching is for Docling output only).
- **Confidence formula**: `final_confidence = baml_confidence * authority_score`

## Test Cases

### Config Validation
- Valid config passes validation
- Missing `project.name` is flagged
- Duplicate concept names are flagged
- Invalid knowledge types are flagged
- Empty concepts list is flagged

### PDF Processing
- PDFs are converted and sections extracted
- Cache is used on second run
- Missing PDFs return None gracefully

### Semantic Matching
- Definition sections match `KnowledgeType.DEFINITION`
- Concept keywords match relevant sections
- Threshold filtering works correctly

### LLM Extraction
- Definitions are extracted with correct confidence scoring
- Examples are extracted and assigned to concepts
- Low-confidence items are filtered out

### CLI
- `defextract validate config.yaml` validates correctly
- `defextract init` outputs valid YAML
- `defextract extract --dry-run` works without API key
- `defextract extract` produces valid JSON output
