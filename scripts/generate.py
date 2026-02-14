#!/usr/bin/env python3
"""Generate a single video from a theme/topic.

Usage:
    python scripts/generate.py --channel unknown_facts --theme "brave dog"
    python scripts/generate.py --channel ai_news --theme "GPT-5 release" --dry-run
    python scripts/generate.py --channel unknown_facts --theme "brave dog" --dry-run --script-only
"""

import asyncio
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from video_pipeline.models import Channel
from video_pipeline.orchestrator import PipelineOrchestrator
from video_pipeline.cost import format_cost_summary

console = Console()


@click.command()
@click.option("--channel", "-c", type=click.Choice([c.value for c in Channel]), required=True, help="Channel to generate for")
@click.option("--theme", "-t", required=True, help="Theme or topic for the video")
@click.option("--dry-run", is_flag=True, default=False, help="Run without API calls (mock data)")
@click.option("--script-only", is_flag=True, default=False, help="Stop after script generation")
@click.option("--series-id", default=None, help="Series ID for episodic content (series channel)")
@click.option("--verbose", "-v", is_flag=True, default=False, help="Enable debug logging")
def main(channel: str, theme: str, dry_run: bool, script_only: bool, series_id: str | None, verbose: bool):
    """Generate a video for a channel and theme."""
    info_lines = [
        f"[bold]Channel:[/bold] {channel}",
        f"[bold]Theme:[/bold] {theme}",
        f"[bold]Dry run:[/bold] {dry_run}",
        f"[bold]Script only:[/bold] {script_only}",
    ]
    if series_id:
        info_lines.append(f"[bold]Series:[/bold] {series_id}")
    console.print(Panel("\n".join(info_lines), title="Video Pipeline", border_style="blue"))

    orchestrator = PipelineOrchestrator(
        channel=Channel(channel),
        theme=theme,
        dry_run=dry_run,
        script_only=script_only,
        series_id=series_id,
        verbose=verbose,
    )

    run = asyncio.run(orchestrator.execute())

    # Summary
    console.print()
    table = Table(title=f"Run {run.run_id} Summary")
    table.add_column("Stage", style="cyan")
    table.add_column("Status", style="bold")
    table.add_column("Review Score")
    table.add_column("Attempts")

    for name, stage in run.stages.items():
        status_style = "green" if stage.status.value == "passed" else "red" if stage.status.value == "failed" else "yellow"
        score = f"{stage.review.score:.1f}/10" if stage.review else "-"
        table.add_row(name, f"[{status_style}]{stage.status.value}[/{status_style}]", score, str(stage.attempts))

    console.print(table)

    if run.script:
        console.print(Panel(
            f"[bold]Title:[/bold] {run.script.title}\n"
            f"[bold]Hook:[/bold] {run.script.hook}\n"
            f"[bold]Scenes:[/bold] {len(run.script.scenes)}\n"
            f"[bold]Duration:[/bold] {run.script.total_duration_seconds:.0f}s",
            title="Script",
            border_style="green",
        ))

    console.print(f"\n{format_cost_summary(run)}")
    from video_pipeline.settings import get_settings
    _settings = get_settings()
    console.print(f"\nState saved: {_settings.state_dir / run.run_id}.json")

    if run.exports:
        console.print(f"Exports ready in: {_settings.drafts_dir / run.run_id / 'exports'}")


if __name__ == "__main__":
    main()
