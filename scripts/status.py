#!/usr/bin/env python3
"""View pipeline run status and history.

Usage:
    python scripts/status.py             # List recent runs
    python scripts/status.py --run abc123  # Details for a specific run
"""

import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from video_pipeline.state import list_runs, load_run
from video_pipeline.cost import format_cost_summary

console = Console()


@click.command()
@click.option("--run", "-r", "run_id", default=None, help="Show details for a specific run")
@click.option("--limit", "-n", default=20, help="Number of recent runs to show")
def main(run_id: str | None, limit: int):
    """View pipeline status."""
    if run_id:
        try:
            run = load_run(run_id)
        except FileNotFoundError:
            console.print(f"[red]Run {run_id} not found[/red]")
            return

        console.print(Panel(
            f"[bold]Run ID:[/bold] {run.run_id}\n"
            f"[bold]Channel:[/bold] {run.channel.value}\n"
            f"[bold]Theme:[/bold] {run.theme}\n"
            f"[bold]Status:[/bold] {run.status}\n"
            f"[bold]Created:[/bold] {run.created_at}\n"
            f"[bold]Dry run:[/bold] {run.dry_run}",
            title="Pipeline Run",
        ))

        table = Table(title="Stages")
        table.add_column("Stage")
        table.add_column("Status")
        table.add_column("Review")
        table.add_column("Attempts")
        table.add_column("Error")

        for name, stage in run.stages.items():
            score = f"{stage.review.score:.1f}/10" if stage.review else "-"
            err = (stage.error or "")[:60]
            table.add_row(name, stage.status.value, score, str(stage.attempts), err)
        console.print(table)

        if run.script:
            console.print(Panel(
                f"Title: {run.script.title}\nHook: {run.script.hook}\n"
                f"Scenes: {len(run.script.scenes)}, Duration: {run.script.total_duration_seconds:.0f}s",
                title="Script",
            ))

        console.print(f"\n{format_cost_summary(run)}")
    else:
        runs = list_runs()[:limit]
        if not runs:
            console.print("No runs found.")
            return

        table = Table(title=f"Recent Runs (last {limit})")
        table.add_column("Run ID")
        table.add_column("Channel")
        table.add_column("Theme")
        table.add_column("Status")
        table.add_column("Cost")
        table.add_column("Created")

        for run in runs:
            style = "green" if run.status == "completed" else "red" if run.status == "failed" else "yellow"
            table.add_row(
                run.run_id, run.channel.value, run.theme[:30],
                f"[{style}]{run.status}[/{style}]",
                f"${run.total_cost_usd:.4f}",
                str(run.created_at)[:19],
            )
        console.print(table)


if __name__ == "__main__":
    main()
