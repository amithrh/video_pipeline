"""Stage 3: Visual Generation — generate video clips or images for each scene.

Now uses:
- Visual Bible for cross-scene consistency (characters, colors, lighting, objects)
- Cinematography Plan for shot-specific camera direction
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from video_pipeline.channels import get_channel_profile
from video_pipeline.log import get_logger
from video_pipeline.media import get_video_duration
from video_pipeline.models import (
    CostEntry, PipelineRun, StageStatus, VisualAsset, VisualResult,
)
from video_pipeline.providers.base import VideoProvider, ImageProvider
from video_pipeline.settings import get_settings
from video_pipeline.stages.visual_bible import build_consistency_prompt
from video_pipeline.stages.cinematography import build_shot_prompt

log = get_logger(__name__)


def _build_visual_prompt(run: PipelineRun, scene) -> str:
    """Build a rich visual prompt for a single scene, layering:
    1. Scene's visual description (from script)
    2. Visual bible consistency injection (characters, colors, lighting)
    3. Cinematography direction (shot type, camera, DoF)
    4. Channel style
    """
    parts = []

    # Core visual description from script
    parts.append(scene.visual_description)

    # Visual bible consistency (if available)
    if run.visual_bible:
        consistency = build_consistency_prompt(
            run.visual_bible,
            scene.scene_number,
            script_scene=scene,
        )
        parts.append(consistency)

    # Cinematography direction (if available)
    if scene.shot_direction:
        shot_desc = build_shot_prompt(scene.shot_direction)
        parts.append(f"CAMERA: {shot_desc}")

    # Channel style fallback (if no visual bible)
    if not run.visual_bible:
        profile = get_channel_profile(run.channel)
        parts.append(f"Style: {profile.visual_style}")

    # Always add format
    parts.append("Vertical format 9:16, cinematic quality, photorealistic.")

    return "\n".join(parts)


async def _generate_scene_visual(
    scene, run: PipelineRun, video_provider: VideoProvider,
    image_provider: ImageProvider, visuals_dir: Path,
) -> tuple[VisualAsset, CostEntry]:
    """Generate visual for a single scene. Returns (asset, cost)."""
    visual_prompt = _build_visual_prompt(run, scene)

    # Get actual audio duration if available (audio drives scene timing)
    audio_duration = scene.duration_seconds
    if run.audio:
        audio_seg = next(
            (a for a in run.audio.segments if a.scene_number == scene.scene_number), None
        )
        if audio_seg and audio_seg.duration_seconds > 0:
            audio_duration = audio_seg.duration_seconds

    # Use video for scenes > 3 seconds, images for shorter/static scenes
    if audio_duration > 3:
        output_path = str(visuals_dir / f"scene_{scene.scene_number:02d}.mp4")
        cost = await video_provider.generate(
            prompt=visual_prompt,
            duration_seconds=audio_duration,
            output_path=output_path,
        )

        # Read actual clip duration (Veo caps at 5-8s)
        actual_clip_duration = get_video_duration(output_path)
        if actual_clip_duration <= 0:
            actual_clip_duration = min(audio_duration, 8.0)  # Veo max

        asset = VisualAsset(
            scene_number=scene.scene_number,
            asset_type="video",
            file_path=output_path,
            duration_seconds=actual_clip_duration,
            provider=video_provider.name,
            prompt_used=visual_prompt,
        )
    else:
        output_path = str(visuals_dir / f"scene_{scene.scene_number:02d}.png")
        cost = await image_provider.generate(
            prompt=visual_prompt,
            output_path=output_path,
            aspect_ratio="9:16",
        )
        asset = VisualAsset(
            scene_number=scene.scene_number,
            asset_type="image",
            file_path=output_path,
            duration_seconds=audio_duration,
            provider=image_provider.name,
            prompt_used=visual_prompt,
        )

    return asset, cost


async def generate_visuals(
    run: PipelineRun,
    video_provider: VideoProvider,
    image_provider: ImageProvider,
) -> VisualResult:
    """Generate visual assets for each scene (concurrent)."""
    stage = run.get_stage("visuals")
    stage.status = StageStatus.RUNNING
    stage.attempts += 1

    if not run.script:
        raise ValueError("No script available for visual generation")

    visuals_dir = get_settings().drafts_dir / run.run_id / "visuals"
    visuals_dir.mkdir(parents=True, exist_ok=True)

    # Generate all scenes concurrently
    tasks = [
        _generate_scene_visual(scene, run, video_provider, image_provider, visuals_dir)
        for scene in run.script.scenes
    ]
    results = await asyncio.gather(*tasks)

    # Collect assets in scene order and track costs
    assets: list[VisualAsset] = []
    for asset, cost in results:
        assets.append(asset)
        run.add_cost(cost)
    assets.sort(key=lambda a: a.scene_number)

    result = VisualResult(assets=assets)
    run.visuals = result
    stage.status = StageStatus.PASSED
    log.info(f"[visuals] {len(assets)} assets generated (bible: {'yes' if run.visual_bible else 'no'})")
    return result
