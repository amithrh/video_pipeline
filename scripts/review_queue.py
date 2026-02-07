#!/usr/bin/env python3
"""Review queue — browse drafts ready for human review.

Usage:
    python scripts/review_queue.py           # List all drafts
    python scripts/review_queue.py --approve abc123 --platform instagram_reels
"""

import json
import shutil
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from video_pipeline.state import list_runs, load_run, save_run

console = Console()


@click.command()
@click.option("--approve", "-a", "approve_id", default=None, help="Approve a run for publishing")
@click.option("--reject", "-r", "reject_id", default=None, help="Reject a run")
@click.option("--platform", "-p", default=None, help="Platform to approve for")
def main(approve_id: str | None, reject_id: str | None, platform: str | None):
    """Manage the review queue."""
    if approve_id:
        run = load_run(approve_id)
        draft_dir = Path(f"output/drafts/{run.run_id}")
        pub_dir = Path(f"output/published/{run.run_id}")

        if platform:
            src = draft_dir / "exports" / platform
            dst = pub_dir / "exports" / platform
            if src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(src, dst, dirs_exist_ok=True)
                console.print(f"[green]Approved {run.run_id} for {platform}[/green]")
            else:
                console.print(f"[red]No export found for {platform}[/red]")
        else:
            if draft_dir.exists():
                pub_dir.mkdir(parents=True, exist_ok=True)
                shutil.copytree(draft_dir, pub_dir, dirs_exist_ok=True)
                console.print(f"[green]Approved {run.run_id} (all platforms)[/green]")

        return

    if reject_id:
        run = load_run(reject_id)
        run.status = "rejected"
        save_run(run)
        console.print(f"[red]Rejected {reject_id}[/red]")
        return

    # List drafts
    runs = [r for r in list_runs() if r.status == "completed"]
    if not runs:
        console.print("No drafts in queue.")
        return

    table = Table(title="Review Queue")
    table.add_column("Run ID")
    table.add_column("Channel")
    table.add_column("Theme")
    table.add_column("Script Score")
    table.add_column("Exports")
    table.add_column("Cost")

    for run in runs:
        script_stage = run.stages.get("script")
        score = f"{script_stage.review.score:.1f}" if script_stage and script_stage.review else "-"
        exports = ", ".join(e.platform.value for e in run.exports) if run.exports else "-"
        table.add_row(run.run_id, run.channel.value, run.theme[:30], score, exports, f"${run.total_cost_usd:.4f}")

    console.print(table)
    console.print("\nUse --approve <run_id> to approve a draft.")


if __name__ == "__main__":
    main()
