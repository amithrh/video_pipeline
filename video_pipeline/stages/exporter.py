"""Stage 5: Export — platform-specific outputs + metadata for drafts/."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from video_pipeline.channels import get_channel_profile
from video_pipeline.log import get_logger
from video_pipeline.models import ExportResult, Platform, PipelineRun, StageStatus
from video_pipeline.providers.base import LLMProvider
from video_pipeline.settings import get_settings

log = get_logger(__name__)

PLATFORM_SPECS = {
    Platform.INSTAGRAM_REELS: {
        "max_duration": 90,
        "aspect_ratio": "9:16",
        "max_file_size_mb": 250,
        "caption_max_chars": 2200,
    },
    Platform.YOUTUBE_SHORTS: {
        "max_duration": 60,
        "aspect_ratio": "9:16",
        "max_file_size_mb": 256,
        "caption_max_chars": 5000,
    },
}


async def export_for_platform(
    run: PipelineRun,
    platform: Platform,
    llm: LLMProvider,
    dry_run: bool = False,
) -> ExportResult:
    """Create platform-specific export with caption and hashtags."""
    profile = get_channel_profile(run.channel)

    # Generate caption + hashtags
    prompt = f"""Write a caption and hashtags for this short-form video.

PLATFORM: {platform.value}
CHANNEL: {profile.display_name}
TITLE: {run.script.title if run.script else run.theme}
THEME: {run.theme}
HOOK: {run.script.hook if run.script else ''}

Channel hashtag prefix: {', '.join(profile.hashtag_prefix)}

Return JSON:
{{
    "caption": "<engaging caption with emojis, under {PLATFORM_SPECS[platform]['caption_max_chars']} chars>",
    "hashtags": ["#tag1", "#tag2", ...]
}}"""

    data, cost = await llm.generate_json(prompt)
    run.add_cost(cost)

    specs = PLATFORM_SPECS[platform]

    # Enforce caption length
    caption = data.get("caption", "")
    max_chars = specs["caption_max_chars"]
    if len(caption) > max_chars:
        caption = caption[:max_chars - 3] + "..."
        log.warning(f"[export] Caption truncated to {max_chars} chars for {platform.value}")

    # Copy assembled video to platform-specific path
    export_dir = get_settings().drafts_dir / run.run_id / "exports" / platform.value
    export_dir.mkdir(parents=True, exist_ok=True)
    video_path = export_dir / "video.mp4"

    warnings: list[str] = []

    if run.assembly and run.assembly.output_path and Path(run.assembly.output_path).exists():
        shutil.copy2(run.assembly.output_path, video_path)

        # Validate duration
        if run.assembly.duration_seconds > specs["max_duration"]:
            warnings.append(
                f"Duration {run.assembly.duration_seconds:.1f}s exceeds "
                f"{platform.value} max of {specs['max_duration']}s"
            )

        # Validate file size
        file_size_mb = video_path.stat().st_size / (1024 * 1024)
        if file_size_mb > specs["max_file_size_mb"]:
            warnings.append(
                f"File size {file_size_mb:.1f}MB exceeds "
                f"{platform.value} max of {specs['max_file_size_mb']}MB"
            )

    for w in warnings:
        log.warning(f"[export] {w}")

    # Write metadata (including any warnings)
    meta = {
        "platform": platform.value,
        "caption": caption,
        "hashtags": data.get("hashtags", []),
        "channel": run.channel.value,
        "theme": run.theme,
        "title": run.script.title if run.script else run.theme,
        "warnings": warnings,
    }
    (export_dir / "metadata.json").write_text(json.dumps(meta, indent=2))

    result = ExportResult(
        platform=platform,
        file_path=str(video_path),
        caption=caption,
        hashtags=data.get("hashtags", []),
        file_size_bytes=video_path.stat().st_size if video_path.exists() else 0,
    )
    return result


async def run_export(run: PipelineRun, llm: LLMProvider, dry_run: bool = False) -> list[ExportResult]:
    """Export for all platforms (concurrent)."""
    stage = run.get_stage("export")
    stage.status = StageStatus.RUNNING
    stage.attempts += 1

    import asyncio
    exports = await asyncio.gather(*(
        export_for_platform(run, platform, llm, dry_run=dry_run)
        for platform in Platform
    ))
    exports = list(exports)

    run.exports = exports
    stage.status = StageStatus.PASSED
    export_dir = get_settings().drafts_dir / run.run_id / "exports"
    log.info(f"[export] {len(exports)} platform exports ready in {export_dir}")
    return exports
