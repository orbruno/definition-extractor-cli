// =============================================================================
// Definition Extraction BAML Schema (Domain-Agnostic)
// =============================================================================
//
// Generic extraction functions that work with any domain.
// Concept hints come from the YAML config at runtime.
// =============================================================================

// -----------------------------------------------------------------------------
// CLASSES - Extracted Knowledge Units
// -----------------------------------------------------------------------------

class ExtractedDef {
  concept_name string @description("Which concept this definition belongs to, chosen from the provided concept hints")
  definition_text string @description("The complete definition text from the source")
  key_elements string[] @description("Core components that make up this definition")
  source_quote string? @description("Direct quote from source if available")
  confidence float @description("Confidence in extraction accuracy (0.0-1.0)")
}

class ExtractedEx {
  concept_name string @description("Which concept this example illustrates, chosen from the provided concept hints")
  example_text string @description("Description of the example")
  source_quote string? @description("Direct quote from source if available")
  confidence float @description("Confidence in extraction accuracy (0.0-1.0)")
}

// -----------------------------------------------------------------------------
// RESULT CLASSES
// -----------------------------------------------------------------------------

class DefinitionExtractionResult {
  definitions ExtractedDef[] @description("All definitions found in the section")
  section_relevance float @description("How relevant this section is for definitions (0.0-1.0)")
}

class ExampleExtractionResult {
  examples ExtractedEx[] @description("All examples found in the section")
  section_relevance float @description("How relevant this section is for examples (0.0-1.0)")
}

// -----------------------------------------------------------------------------
// FUNCTIONS
// -----------------------------------------------------------------------------

function ExtractDefinitions(
  section_text: string,
  section_name: string,
  source_file: string,
  source_type: string,
  concept_hints: string[]
) -> DefinitionExtractionResult {
  client GeminiFlash

  prompt #"
    You are extracting formal definitions from a document section.

    **Source Information:**
    - File: {{ source_file }}
    - Source Type: {{ source_type }}
    - Section: {{ section_name }}

    **Concepts to look for (assign each definition to one of these):**
    {{ concept_hints }}

    **Section Text:**
    {{ section_text }}

    **Task:** Extract all formal definitions found in this section.

    **Guidelines:**
    - Look for explicit definitions (e.g., "X is defined as...", "X means...", "X refers to...")
    - Capture the complete definition text
    - Identify the key elements that make up the definition
    - Assign each definition to the most appropriate concept from the hints above
    - If a definition does not match any concept hint, use the closest match
    - Include direct quotes when available
    - Assign confidence based on clarity and explicitness

    **Confidence scoring:**
    - 0.9-1.0: Explicit, formal definition with clear structure
    - 0.7-0.9: Clear definition but may lack some elements
    - 0.5-0.7: Implicit definition or partial
    - Below 0.5: Very unclear or fragmentary (skip these)

    {{ ctx.output_format }}
  "#
}

function ExtractExamples(
  section_text: string,
  section_name: string,
  source_file: string,
  source_type: string,
  concept_hints: string[]
) -> ExampleExtractionResult {
  client GeminiFlash

  prompt #"
    You are extracting examples and case studies from a document section.

    **Source Information:**
    - File: {{ source_file }}
    - Source Type: {{ source_type }}
    - Section: {{ section_name }}

    **Concepts to look for (assign each example to one of these):**
    {{ concept_hints }}

    **Section Text:**
    {{ section_text }}

    **Task:** Extract all examples found in this section.

    **Guidelines:**
    - Look for real-world implementations, case studies, and illustrations
    - Assign each example to the most appropriate concept from the hints above
    - Capture key details: what was done, by whom, where, and outcomes
    - Include direct quotes when available

    **Confidence scoring:**
    - 0.9-1.0: Detailed, verifiable example with clear outcomes
    - 0.7-0.9: Clear example but may lack some details
    - 0.5-0.7: Partial or brief example
    - Below 0.5: Very unclear (skip these)

    {{ ctx.output_format }}
  "#
}
