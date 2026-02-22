#!/usr/bin/env python3
"""FastAPI REST server for video_pipeline.

Provides REST endpoints to trigger video generation and poll status.
Bridges the CLI-based video_pipeline with the Next.js UI.

Usage:
    uvicorn api_server:app --reload --port 8000
"""

import asyncio
import sys
from pathlib import Path
from typing import Optional
from datetime import datetime

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from video_pipeline.models import Channel, PipelineRun, PipelineStatus, StageStatus
from video_pipeline.orchestrator import PipelineOrchestrator
from video_pipeline.state import save_run, load_run
from video_pipeline.settings import get_settings

app = FastAPI(title="Video Pipeline API", version="0.1.0")

# CORS middleware for Next.js UI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],  # Next.js dev servers
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job tracking (in production, use Redis/DB)
active_jobs: dict[str, PipelineRun] = {}


# ── Request/Response Models ──────────────────────────────────────────

class GenerateRequest(BaseModel):
    """Request to start video generation."""
    theme: str
    channel: str = "unknown_facts"  # "unknown_facts", "ai_news", "series"
    prompt: Optional[str] = None  # Optional custom scene prompt
    duration: int = 30  # Target duration in seconds
    aspect_ratio: str = "9:16"  # Vertical video by default
    dry_run: bool = False
    script_only: bool = False
    series_id: Optional[str] = None


class GenerateResponse(BaseModel):
    """Response after starting generation."""
    job_id: str
    status: str
    message: str
    run_id: str


class JobStatusResponse(BaseModel):
    """Job status response."""
    job_id: str
    run_id: str
    status: str  # "created", "running", "completed", "failed"
    progress: int  # 0-100
    current_stage: Optional[str] = None
    stages: dict[str, dict] = {}
    output_url: Optional[str] = None
    error: Optional[str] = None
    created_at: datetime
    total_cost_usd: float = 0.0


class JobOutputResponse(BaseModel):
    """Final output response."""
    job_id: str
    run_id: str
    status: str
    video_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    duration_seconds: float = 0.0
    exports: list[dict] = []
    metadata: dict = {}


# ── Helper Functions ─────────────────────────────────────────────────

def calculate_progress(run: PipelineRun) -> int:
    """Calculate overall progress percentage based on completed stages."""
    total_stages = 8  # 0-7: research, script, visual_bible, cinematography, audio, visuals, assembly, export
    completed = sum(1 for s in run.stages.values() if s.status == StageStatus.PASSED)
    return int((completed / total_stages) * 100)


def get_current_stage(run: PipelineRun) -> Optional[str]:
    """Get the currently running or last failed stage."""
    for name, stage in run.stages.items():
        if stage.status == StageStatus.RUNNING:
            return name
        if stage.status == StageStatus.FAILED:
            return f"{name} (failed)"
    return None


async def run_pipeline_async(job_id: str, request: GenerateRequest):
    """Run the pipeline orchestrator in the background."""
    try:
        orchestrator = PipelineOrchestrator(
            channel=Channel(request.channel),
            theme=request.theme,
            dry_run=request.dry_run,
            script_only=request.script_only,
            series_id=request.series_id,
            verbose=True,
        )

        run = await orchestrator.execute()
        active_jobs[job_id] = run

    except Exception as e:
        # Create a failed run record
        if job_id in active_jobs:
            run = active_jobs[job_id]
            run.status = PipelineStatus.FAILED
            stage = run.get_stage("error")
            stage.status = StageStatus.FAILED
            stage.error = str(e)
            save_run(run)


# ── API Endpoints ────────────────────────────────────────────────────

@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "service": "Video Pipeline API",
        "status": "running",
        "version": "0.1.0"
    }


@app.post("/api/generate", response_model=GenerateResponse)
async def generate_video(request: GenerateRequest, background_tasks: BackgroundTasks):
    """Start a new video generation job.

    Args:
        request: Generation parameters including theme, channel, etc.
        background_tasks: FastAPI background task manager

    Returns:
        Job ID and initial status
    """
    # Validate channel
    try:
        Channel(request.channel)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid channel: {request.channel}. Must be one of: unknown_facts, ai_news, series"
        )

    # Create initial run object
    run = PipelineRun(
        channel=Channel(request.channel),
        theme=request.theme,
        dry_run=request.dry_run,
        series_id=request.series_id,
    )

    job_id = run.run_id
    active_jobs[job_id] = run

    # Start pipeline in background
    background_tasks.add_task(run_pipeline_async, job_id, request)

    return GenerateResponse(
        job_id=job_id,
        run_id=run.run_id,
        status="created",
        message=f"Video generation started for theme: {request.theme}"
    )


@app.get("/api/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    """Poll the status of a generation job.

    Args:
        job_id: The job ID returned from /api/generate

    Returns:
        Current job status, progress, and stage information
    """
    # Try to load from active memory first
    if job_id in active_jobs:
        run = active_jobs[job_id]
    else:
        # Try to load from disk
        try:
            run = load_run(job_id)
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    # Build stages dict
    stages_dict = {}
    for name, stage in run.stages.items():
        stages_dict[name] = {
            "status": stage.status.value,
            "attempts": stage.attempts,
            "started_at": stage.started_at.isoformat() if stage.started_at else None,
            "completed_at": stage.completed_at.isoformat() if stage.completed_at else None,
            "error": stage.error,
            "review_score": stage.review.score if stage.review else None,
        }

    # Get output URL if completed
    output_url = None
    if run.status == PipelineStatus.COMPLETED and run.exports:
        # Get the first export's file path
        settings = get_settings()
        export_dir = settings.drafts_dir / run.run_id / "exports"
        if run.exports:
            # Return relative path or construct URL
            export_path = Path(run.exports[0].file_path)
            if export_path.exists():
                output_url = f"/outputs/{run.run_id}/{export_path.name}"

    return JobStatusResponse(
        job_id=job_id,
        run_id=run.run_id,
        status=run.status.value,
        progress=calculate_progress(run),
        current_stage=get_current_stage(run),
        stages=stages_dict,
        output_url=output_url,
        error=None,  # Could extract from failed stages
        created_at=run.created_at,
        total_cost_usd=run.total_cost_usd,
    )


@app.get("/api/jobs/{job_id}/output", response_model=JobOutputResponse)
async def get_job_output(job_id: str):
    """Get the final output of a completed job.

    Args:
        job_id: The job ID

    Returns:
        Video URL, metadata, and export information
    """
    # Load run
    if job_id in active_jobs:
        run = active_jobs[job_id]
    else:
        try:
            run = load_run(job_id)
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    if run.status != PipelineStatus.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail=f"Job {job_id} is not completed yet. Status: {run.status.value}"
        )

    # Get video URL
    video_url = None
    thumbnail_url = None
    duration = 0.0

    if run.assembly:
        video_url = str(run.assembly.output_path)
        duration = run.assembly.duration_seconds

    # Build exports list
    exports_list = []
    for export in run.exports:
        exports_list.append({
            "platform": export.platform.value,
            "file_path": export.file_path,
            "thumbnail_path": export.thumbnail_path,
            "caption": export.caption,
            "hashtags": export.hashtags,
            "file_size_bytes": export.file_size_bytes,
        })

    # Build metadata
    metadata = {
        "theme": run.theme,
        "channel": run.channel.value,
        "script_title": run.script.title if run.script else None,
        "total_scenes": len(run.script.scenes) if run.script else 0,
        "total_cost_usd": run.total_cost_usd,
        "created_at": run.created_at.isoformat(),
    }

    return JobOutputResponse(
        job_id=job_id,
        run_id=run.run_id,
        status=run.status.value,
        video_url=video_url,
        thumbnail_url=thumbnail_url,
        duration_seconds=duration,
        exports=exports_list,
        metadata=metadata,
    )


@app.delete("/api/jobs/{job_id}")
async def cancel_job(job_id: str):
    """Cancel a running job.

    Args:
        job_id: The job ID to cancel

    Returns:
        Cancellation confirmation
    """
    if job_id in active_jobs:
        run = active_jobs[job_id]
        if run.status == PipelineStatus.RUNNING:
            # In a real implementation, you'd need to signal the orchestrator to stop
            # For now, just mark as failed
            run.status = PipelineStatus.FAILED
            stage = run.get_stage("cancellation")
            stage.status = StageStatus.FAILED
            stage.error = "Job cancelled by user"
            save_run(run)
            return {"message": f"Job {job_id} cancelled"}
        else:
            raise HTTPException(status_code=400, detail=f"Job {job_id} is not running")
    else:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")


@app.get("/api/jobs")
async def list_jobs(limit: int = 20):
    """List recent jobs.

    Args:
        limit: Maximum number of jobs to return

    Returns:
        List of job summaries
    """
    settings = get_settings()
    state_files = sorted(
        settings.state_dir.glob("*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True
    )[:limit]

    jobs = []
    for state_file in state_files:
        try:
            run = load_run(state_file.stem)
            jobs.append({
                "job_id": run.run_id,
                "theme": run.theme,
                "channel": run.channel.value,
                "status": run.status.value,
                "progress": calculate_progress(run),
                "created_at": run.created_at.isoformat(),
                "total_cost_usd": run.total_cost_usd,
            })
        except Exception:
            continue

    return {"jobs": jobs, "total": len(jobs)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
