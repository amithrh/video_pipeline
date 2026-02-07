#!/usr/bin/env python3
"""Re-export a completed run for a specific platform.

Usage:
    python scripts/export.py --run abc123 --platform instagram_reels
"""

import asyncio
import sys
from pathlib import Path

import click
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from video_pipeline.models import Platform
from video_pipeline.state import load_run, save_run
from video_pipeline.providers.registry import get_llm
from video_pipeline.providers.dry import DryLLMProvider
from video_pipeline.stages.exporter import export_for_platform

console = Console()


@click.command()
@click.option("--run", "-r", "run_id", required=True, help="Run ID to export")
@click.option("--platform", "-p", type=click.Choice([p.value for p in Platform]), required=True, help="Target platform")
@click.option("--dry-run", is_flag=True, default=False, help="Use mock LLM for caption generation")
def main(run_id: str, platform: str, dry_run: bool):
    """Re-export a run for a platform."""
    run = load_run(run_id)
    llm = DryLLMProvider() if dry_run else get_llm(role="generator")
    plat = Platform(platform)

    result = asyncio.run(export_for_platform(run, plat, llm, dry_run=dry_run))
    save_run(run)

    console.print(f"[green]Exported {run_id} for {platform}[/green]")
    console.print(f"  Caption: {result.caption[:80]}...")
    console.print(f"  Hashtags: {', '.join(result.hashtags[:5])}")
    console.print(f"  Path: {result.file_path}")


if __name__ == "__main__":
    main()
