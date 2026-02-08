"""
Persistence layer for Definition Extractor CLI.

Writes extraction results to a single JSON output file.
"""

import json
import logging
from pathlib import Path

from .models import ExtractionResult

logger = logging.getLogger(__name__)


def save_results(result: ExtractionResult, output_dir: Path) -> Path:
    """
    Save extraction results to JSON.

    Args:
        result: Complete extraction result.
        output_dir: Directory to write the output file.

    Returns:
        Path to the saved JSON file.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "extraction_results.json"

    data = result.model_dump(mode="json")
    data["statistics"] = result.statistics
    for concept_data, concept_obj in zip(data["concepts"], result.concepts):
        concept_data["best_definition"] = concept_obj.best_definition
        concept_data["best_confidence"] = concept_obj.best_confidence

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    logger.info(f"Results saved to {output_path}")
    return output_path
