"""Stage 3: Visual Generation — generate video clips or images for each scene.

Now uses:
- Visual Bible for cross-scene consistency (characters, colors, lighting, objects)
- Cinematography Plan for shot-specific camera direction
"""

from __future__ import annotations

import asyncio
import math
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


def _plan_video_segments(
    target_duration: float,
    min_clip_seconds: int = 5,
    max_clip_seconds: int = 8,
) -> list[int]:
    """Plan clip durations within provider limits to cover target duration."""
    if target_duration <= max_clip_seconds:
        return [max(min_clip_seconds, min(max_clip_seconds, int(round(target_duration))))]

    segment_count = max(1, math.ceil(target_duration / max_clip_seconds))

    # Start with an even split, then clamp to supported range.
    base = int(target_duration // segment_count)
    remainder = int(round(target_duration - (base * segment_count)))
    durations = [base] * segment_count
    for i in range(remainder):
        durations[i % segment_count] += 1
    durations = [max(min_clip_seconds, min(max_clip_seconds, d)) for d in durations]

    total = sum(durations)
    # If clamping made us short, bump segments up until we cover target.
    idx = 0
    guard = segment_count * 32
    while total < target_duration and idx < guard:
        pos = idx % segment_count
        if durations[pos] < max_clip_seconds:
            durations[pos] += 1
            total += 1
        idx += 1

    # Reduce avoidable overrun while staying above target and min clip length.
    idx = 0
    while total - 1 >= target_duration and idx < guard:
        pos = idx % segment_count
        if durations[pos] > min_clip_seconds:
            durations[pos] -= 1
            total -= 1
        idx += 1

    return durations


def _combine_costs(costs: list[CostEntry], provider: str, operation: str) -> CostEntry:
    total = CostEntry(provider=provider, operation=operation, input_units=0, output_units=0, cost_usd=0.0)
    for cost in costs:
        total.input_units += cost.input_units
        total.output_units += cost.output_units
        total.cost_usd += cost.cost_usd
    total.cost_usd = round(total.cost_usd, 6)
    return total


async def _concat_video_parts(part_paths: list[str], output_path: str) -> None:
    """Concatenate video-only parts into one mp4."""
    if not part_paths:
        raise RuntimeError("No video parts to concatenate")
    if len(part_paths) == 1:
        Path(output_path).write_bytes(Path(part_paths[0]).read_bytes())
        return

    input_args: list[str] = []
    concat_inputs: list[str] = []
    for i, part_path in enumerate(part_paths):
        input_args.extend(["-i", part_path])
        concat_inputs.append(f"[{i}:v]")

    filter_complex = f"{''.join(concat_inputs)}concat=n={len(part_paths)}:v=1:a=0[outv]"
    cmd = [
        "ffmpeg", "-y",
        *input_args,
        "-filter_complex", filter_complex,
        "-map", "[outv]",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        output_path,
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg concat failed: {stderr.decode()[-300:]}")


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
        # Veo clip limit is 8s max; split long scene into stitched parts to avoid freeze-frame filler.
        if video_provider.name == "veo" and audio_duration > 8.0:
            segment_durations = _plan_video_segments(audio_duration, min_clip_seconds=5, max_clip_seconds=8)
            log.info(
                f"[visuals] Scene {scene.scene_number}: splitting {audio_duration:.1f}s "
                f"into {len(segment_durations)} Veo clips ({segment_durations})"
            )
            part_paths: list[str] = []
            part_costs: list[CostEntry] = []
            for i, seg_duration in enumerate(segment_durations, start=1):
                part_path = str(visuals_dir / f"scene_{scene.scene_number:02d}_part{i:02d}.mp4")
                continuity = (
                    f"\nCONTINUATION PART {i}/{len(segment_durations)}: keep the same "
                    "characters, wardrobe, setting, lighting, and camera language; "
                    "advance motion naturally from previous part."
                )
                part_cost = await video_provider.generate(
                    prompt=visual_prompt + continuity,
                    duration_seconds=seg_duration,
                    output_path=part_path,
                )
                part_paths.append(part_path)
                part_costs.append(part_cost)

            await _concat_video_parts(part_paths, output_path)
            for part_path in part_paths:
                Path(part_path).unlink(missing_ok=True)
            cost = _combine_costs(part_costs, provider=video_provider.name, operation="video")
        else:
            cost = await video_provider.generate(
                prompt=visual_prompt,
                duration_seconds=audio_duration,
                output_path=output_path,
            )

        # Read actual clip duration (Veo caps at 5-8s)
        actual_clip_duration = get_video_duration(output_path)
        if actual_clip_duration <= 0:
            if video_provider.name == "veo" and audio_duration > 8.0:
                actual_clip_duration = audio_duration
            else:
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
