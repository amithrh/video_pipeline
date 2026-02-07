#!/usr/bin/env python3
"""Batch generate videos from a JSON file.

Usage:
    python scripts/batch.py --input batch.json --dry-run

batch.json format:
[
    {"channel": "unknown_facts", "theme": "brave dog"},
    {"channel": "ai_news", "theme": "GPT-5 release"}
]
"""

import asyncio
import json
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from video_pipeline.models import Channel
from video_pipeline.orchestrator import PipelineOrchestrator

console = Console()


@click.command()
@click.option("--input", "-i", "input_file", required=True, type=click.Path(exists=True), help="JSON file with batch items")
@click.option("--dry-run", is_flag=True, default=False, help="Run without API calls")
@click.option("--script-only", is_flag=True, default=False, help="Stop after script generation")
def main(input_file: str, dry_run: bool, script_only: bool):
    """Run batch video generation."""
    items = json.loads(Path(input_file).read_text())
    console.print(f"Loaded {len(items)} items from {input_file}")

    results = []
    for idx, item in enumerate(items, 1):
        console.rule(f"[{idx}/{len(items)}] {item['channel']} — {item['theme']}")
        try:
            orch = PipelineOrchestrator(
                channel=Channel(item["channel"]),
                theme=item["theme"],
                dry_run=dry_run,
                script_only=script_only,
            )
            run = asyncio.run(orch.execute())
            results.append({"theme": item["theme"], "status": run.status, "run_id": run.run_id, "cost": run.total_cost_usd})
        except Exception as e:
            console.print(f"[red]Failed: {e}[/red]")
            results.append({"theme": item["theme"], "status": "error", "run_id": "-", "cost": 0})

    # Summary table
    console.print()
    table = Table(title="Batch Results")
    table.add_column("Theme")
    table.add_column("Status")
    table.add_column("Run ID")
    table.add_column("Cost")
    for r in results:
        style = "green" if r["status"] == "completed" else "red"
        table.add_row(r["theme"], f"[{style}]{r['status']}[/{style}]", r["run_id"], f"${r['cost']:.4f}")
    console.print(table)


if __name__ == "__main__":
    main()
