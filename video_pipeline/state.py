"""JSON-based state persistence for pipeline runs."""

from __future__ import annotations

import json
from pathlib import Path

from video_pipeline.models import PipelineRun
from video_pipeline.settings import get_settings


def _state_path(run_id: str) -> Path:
    settings = get_settings()
    settings.state_dir.mkdir(parents=True, exist_ok=True)
    return settings.state_dir / f"{run_id}.json"


def save_run(run: PipelineRun) -> Path:
    path = _state_path(run.run_id)
    path.write_text(run.model_dump_json(indent=2))
    return path


def load_run(run_id: str) -> PipelineRun:
    path = _state_path(run_id)
    if not path.exists():
        raise FileNotFoundError(f"No state file for run {run_id}")
    return PipelineRun.model_validate_json(path.read_text())


def list_runs() -> list[PipelineRun]:
    settings = get_settings()
    state_dir = settings.state_dir
    if not state_dir.exists():
        return []
    runs = []
    for f in sorted(state_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            runs.append(PipelineRun.model_validate_json(f.read_text()))
        except Exception:
            continue
    return runs
