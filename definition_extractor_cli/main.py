"""
CLI entry point for Definition Extractor.

Commands:
  extract  - Process PDFs and extract definitions
  validate - Validate a YAML config file
  init     - Generate a starter config file
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.logging import RichHandler
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()


def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        handlers=[RichHandler(console=console, show_path=False, rich_tracebacks=True)],
    )


@click.group()
@click.version_option(package_name="definition-extractor-cli")
def cli():
    """Definition Extractor - Extract structured definitions from PDFs."""


@cli.command()
@click.argument("pdf_dir", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option("-c", "--config", "config_path", required=True, type=click.Path(exists=True, path_type=Path), help="YAML config file")
@click.option("-o", "--output", "output_dir", type=click.Path(path_type=Path), default=None, help="Output directory (overrides config)")
@click.option("--dry-run", is_flag=True, help="Run PDF processing + matching without LLM calls")
@click.option("-v", "--verbose", is_flag=True, help="Enable verbose logging")
def extract(pdf_dir: Path, config_path: Path, output_dir: Path | None, dry_run: bool, verbose: bool):
    """Process PDFs and extract structured definitions.

    PDF_DIR is the directory containing PDF files to process.
    """
    _setup_logging(verbose)

    from .config import load_config, ConfigError

    try:
        config = load_config(config_path)
    except ConfigError as e:
        console.print(f"[red]Config error:[/red] {e}")
        sys.exit(1)

    effective_output = output_dir or Path(config.settings.output_dir)

    console.print(f"\n[bold]Project:[/bold] {config.project_name}")
    console.print(f"[bold]PDFs:[/bold] {pdf_dir}")
    console.print(f"[bold]Output:[/bold] {effective_output}")
    console.print(f"[bold]Concepts:[/bold] {len(config.concepts)}")
    if dry_run:
        console.print("[yellow]DRY RUN - no LLM calls will be made[/yellow]")
    console.print()

    # Phase 1: Process PDFs
    from .processor import PDFProcessor

    processor = PDFProcessor(config, cache_dir=effective_output / ".cache")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Processing PDFs with Docling...", total=None)
        all_sections = processor.process_directory(pdf_dir)
        progress.update(task, completed=True)

    if not all_sections:
        console.print("[red]No PDFs could be processed.[/red]")
        sys.exit(1)

    console.print(f"[green]Processed {len(all_sections)} PDF(s)[/green]\n")

    # Phase 2: Semantic matching
    from .matcher import SectionMatcher

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Loading embedding model & matching sections...", total=None)
        matcher = SectionMatcher(config)

        all_matches: dict[str, dict] = {}
        for filename, sections in all_sections.items():
            all_matches[filename] = matcher.match_all(sections)
        progress.update(task, completed=True)

    # Print matching summary
    _print_match_summary(all_matches, config)

    if dry_run:
        console.print("\n[yellow]Dry run complete. No LLM extraction performed.[/yellow]")
        return

    # Phase 3: LLM extraction
    if not os.environ.get("GOOGLE_API_KEY"):
        console.print("[red]GOOGLE_API_KEY environment variable is not set.[/red]")
        console.print("Set it to use Gemini for extraction, or use --dry-run to skip LLM calls.")
        sys.exit(1)

    from .extractor import DefinitionExtractor
    from .models import ExtractionResult, ConceptResult
    from .persistence import save_results

    extractor = DefinitionExtractor(config)

    concept_results: dict[str, ConceptResult] = {}

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        for filename, matches in all_matches.items():
            task = progress.add_task(f"Extracting from {filename}...", total=None)
            file_results = extractor.extract_from_matches(matches, filename)

            for name, result in file_results.items():
                if name not in concept_results:
                    concept_results[name] = result
                else:
                    existing = concept_results[name]
                    concept_results[name] = ConceptResult(
                        concept_name=existing.concept_name,
                        display_name=existing.display_name,
                        definitions=[*existing.definitions, *result.definitions],
                        examples=[*existing.examples, *result.examples],
                        sources=[*existing.sources, *result.sources],
                    )
                    concept_results[name].compute_best()

            progress.update(task, completed=True)

    # Build final result
    extraction_result = ExtractionResult(
        project_name=config.project_name,
        sources_processed=len(all_sections),
        concepts=list(concept_results.values()),
    )

    output_path = save_results(extraction_result, effective_output)

    # Print results summary
    _print_results_summary(extraction_result)
    console.print(f"\n[green]Results saved to {output_path}[/green]")


@cli.command()
@click.argument("config_path", type=click.Path(path_type=Path))
def validate(config_path: Path):
    """Validate a YAML configuration file."""
    from .config import validate_config

    console.print(f"Validating: {config_path}\n")

    issues = validate_config(config_path)

    if not issues:
        console.print("[green]Config is valid.[/green]")
    else:
        console.print(f"[red]Found {len(issues)} issue(s):[/red]\n")
        for issue in issues:
            console.print(f"  [red]x[/red] {issue}")
        sys.exit(1)


@cli.command()
def init():
    """Generate a starter YAML configuration to stdout."""
    from .config import generate_starter_config

    click.echo(generate_starter_config())


def _print_match_summary(all_matches: dict, config) -> None:
    """Print a table summarizing matched sections per concept per file."""
    table = Table(title="Section Matching Summary")
    table.add_column("PDF File", style="cyan")
    table.add_column("Concept", style="green")
    table.add_column("Sections Matched", justify="right")
    table.add_column("Best Similarity", justify="right")

    for filename, matches in all_matches.items():
        for concept in config.concepts:
            concept_matches = matches.get(concept.name, [])
            if concept_matches:
                best_sim = max(m["similarity"] for m in concept_matches)
                table.add_row(
                    filename,
                    concept.display_name,
                    str(len(concept_matches)),
                    f"{best_sim:.2f}",
                )

    console.print(table)


def _print_results_summary(result: ExtractionResult) -> None:
    """Print extraction results summary table."""
    result.compute_statistics()

    table = Table(title="Extraction Results")
    table.add_column("Concept", style="cyan")
    table.add_column("Definitions", justify="right")
    table.add_column("Examples", justify="right")
    table.add_column("Best Confidence", justify="right")

    for concept in result.concepts:
        table.add_row(
            concept.display_name,
            str(len(concept.definitions)),
            str(len(concept.examples)),
            f"{concept.best_confidence:.3f}" if concept.best_confidence > 0 else "-",
        )

    console.print(table)

    stats = result.statistics
    console.print(f"\n[bold]Total:[/bold] {stats.get('total_definitions', 0)} definitions, {stats.get('total_examples', 0)} examples from {stats.get('pdfs_processed', 0)} PDF(s)")
