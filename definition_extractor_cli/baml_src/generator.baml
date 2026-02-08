// BAML Generator Configuration
// Generates Python client code for type-safe LLM calls

generator target {
  output_type python/pydantic
  output_dir "../baml_client"
  version "0.218.0"
  default_client_mode "sync"
}
