"""Stage 2: Audio Generation — TTS for each scene's narration."""

from __future__ import annotations

import asyncio
from pathlib import Path

from video_pipeline.channels import get_channel_profile
from video_pipeline.log import get_logger
from video_pipeline.models import (
    AudioResult, AudioSegment, PipelineRun, StageStatus,
)
from video_pipeline.providers.base import TTSProvider
from video_pipeline.settings import get_settings

log = get_logger(__name__)


async def _synthesize_scene(scene, tts, voice, audio_dir) -> tuple[AudioSegment, list]:
    """Synthesize a single scene's audio. Returns (segment, [cost])."""
    output_path = str(audio_dir / f"scene_{scene.scene_number:02d}.mp3")
    duration, cost = await tts.synthesize(
        text=scene.narration,
        voice_id=voice.voice_id,
        output_path=output_path,
        speed=voice.speed,
    )
    segment = AudioSegment(
        scene_number=scene.scene_number,
        file_path=output_path,
        duration_seconds=duration,
        voice_id=voice.voice_id,
        provider=tts.name,
    )
    return segment, cost


async def generate_audio(run: PipelineRun, tts: TTSProvider) -> AudioResult:
    """Generate TTS audio for each scene in the script (concurrent)."""
    stage = run.get_stage("audio")
    stage.status = StageStatus.RUNNING
    stage.attempts += 1

    if not run.script:
        raise ValueError("No script available for audio generation")

    profile = get_channel_profile(run.channel)
    voice = profile.voice

    audio_dir = get_settings().drafts_dir / run.run_id / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    # Synthesize all scenes concurrently
    tasks = [
        _synthesize_scene(scene, tts, voice, audio_dir)
        for scene in run.script.scenes
    ]
    results = await asyncio.gather(*tasks)

    # Collect segments in scene order and track costs
    segments: list[AudioSegment] = []
    for segment, cost in results:
        segments.append(segment)
        run.add_cost(cost)
    segments.sort(key=lambda s: s.scene_number)

    result = AudioResult(
        segments=segments,
        total_duration_seconds=sum(s.duration_seconds for s in segments),
    )
    run.audio = result
    stage.status = StageStatus.PASSED
    log.info(f"[audio] {len(segments)} segments, {result.total_duration_seconds:.1f}s total")
    return result
