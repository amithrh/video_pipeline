"""Stage 6: Assembly — FFmpeg compose audio + visuals + text overlays + music.

Audio-driven assembly:
- Audio duration drives each scene's length
- If video clip is shorter than audio, last frame is frozen to fill
- Text overlays burned in with drawtext filter
- Background music mixed at low volume under narration
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from video_pipeline.channels import get_channel_profile
from video_pipeline.log import get_logger
from video_pipeline.models import AssemblyResult, Channel, PipelineRun, StageStatus
from video_pipeline.settings import get_settings

log = get_logger(__name__)

# ── Text overlay styles per channel ──────────────────────────────────

TEXT_STYLES = {
    Channel.UNKNOWN_FACTS: {
        "fontsize": 64,
        "fontcolor": "white",
        "borderw": 3,
        "bordercolor": "black",
        "font": "Arial",
        "y_position": "h*0.82",  # bottom area
        "box": 0,
    },
    Channel.AI_NEWS: {
        "fontsize": 48,
        "fontcolor": "white",
        "borderw": 2,
        "bordercolor": "black",
        "font": "Arial",
        "y_position": "h*0.85",
        "box": 1,
        "boxcolor": "black@0.6",
        "boxborderw": 12,
    },
    Channel.SERIES: {
        "fontsize": 56,
        "fontcolor": "white",
        "borderw": 2,
        "bordercolor": "black",
        "font": "Arial",
        "y_position": "h*0.80",
        "box": 0,
    },
}

# ── Background music tracks (bundled per mood) ──────────────────────

MUSIC_DIR = Path(__file__).resolve().parent.parent.parent / "assets" / "music"

CHANNEL_MUSIC = {
    Channel.UNKNOWN_FACTS: "dark_ambient.mp3",
    Channel.AI_NEWS: "upbeat_tech.mp3",
    Channel.SERIES: "tension_drone.mp3",
}


def _get_music_path(channel: Channel) -> Path | None:
    """Get background music file for channel, if it exists."""
    filename = CHANNEL_MUSIC.get(channel)
    if filename:
        path = MUSIC_DIR / filename
        if path.exists():
            return path
    return None


def _escape_drawtext(text: str) -> str:
    """Escape text for FFmpeg drawtext filter.

    Must escape: backslash, single quote, colon, percent, semicolon,
    square brackets, and curly braces — all of which break filter syntax.
    """
    return (
        text.replace("\\", "\\\\")
        .replace("'", "\u2019")  # replace with typographic apostrophe (safe in drawtext)
        .replace(":", "\\:")
        .replace("%", "%%")
        .replace(";", "\\;")
        .replace("[", "\\[")
        .replace("]", "\\]")
        .replace("{", "\\{")
        .replace("}", "\\}")
    )


def _build_scene_filter(
    scene_idx: int,
    video_input_idx: int,
    audio_input_idx: int | None,
    asset_type: str,
    video_duration: float,
    audio_duration: float,
    text_overlay: str,
    channel: Channel,
) -> tuple[list[str], str, str]:
    """Build FFmpeg filter for a single scene.

    Returns (extra_input_args, filter_string, concat_label_pair).
    Audio drives duration. If video is shorter, last frame is frozen.
    """
    style = TEXT_STYLES.get(channel, TEXT_STYLES[Channel.UNKNOWN_FACTS])
    target_duration = audio_duration if audio_duration > 0 else video_duration

    v_label = f"v{scene_idx}"
    a_label = f"a{scene_idx}"
    filters = []

    # ── Video track ──
    if asset_type == "video":
        # Scale to 1080x1920
        base_filter = (
            f"[{video_input_idx}:v]scale=1080:1920:force_original_aspect_ratio=decrease,"
            f"pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30"
        )

        # If video is shorter than audio, use tpad to freeze last frame
        if video_duration > 0 and target_duration > video_duration + 0.5:
            freeze_duration = target_duration - video_duration
            base_filter += f",tpad=stop_mode=clone:stop_duration={freeze_duration:.2f}"

        # Trim to exact target duration
        base_filter += f",trim=0:{target_duration:.2f},setpts=PTS-STARTPTS"
    else:
        # Image — loop for target duration
        base_filter = (
            f"[{video_input_idx}:v]scale=1080:1920:force_original_aspect_ratio=decrease,"
            f"pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,"
            f"trim=0:{target_duration:.2f},setpts=PTS-STARTPTS"
        )

    # ── Text overlay ──
    if text_overlay and text_overlay.strip():
        escaped = _escape_drawtext(text_overlay.strip())
        drawtext = (
            f"drawtext=text='{escaped}'"
            f":fontsize={style['fontsize']}"
            f":fontcolor={style['fontcolor']}"
            f":borderw={style['borderw']}"
            f":bordercolor={style['bordercolor']}"
            f":x=(w-text_w)/2"
            f":y={style['y_position']}"
        )
        if style.get("box"):
            drawtext += f":box=1:boxcolor={style['boxcolor']}:boxborderw={style['boxborderw']}"
        base_filter += f",{drawtext}"

    filters.append(f"{base_filter}[{v_label}]")

    # ── Audio track ──
    if audio_input_idx is not None:
        filters.append(
            f"[{audio_input_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,"
            f"atrim=0:{target_duration:.2f},asetpts=PTS-STARTPTS[{a_label}]"
        )
    else:
        filters.append(
            f"anullsrc=r=44100:cl=stereo,atrim=0:{target_duration:.2f},asetpts=PTS-STARTPTS[{a_label}]"
        )

    return filters, f"[{v_label}]", f"[{a_label}]"


async def assemble(run: PipelineRun, dry_run: bool = False) -> AssemblyResult:
    """Compose all audio + visual segments into a single video.

    Audio-driven: each scene's duration matches its audio.
    Video shorter than audio → freeze last frame.
    Text overlays burned in.
    Background music mixed under narration.
    """
    stage = run.get_stage("assembly")
    stage.status = StageStatus.RUNNING
    stage.attempts += 1

    output_path = str(get_settings().drafts_dir / run.run_id / "assembled.mp4")
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    if dry_run:
        Path(output_path).write_bytes(b"[DRY RUN ASSEMBLED VIDEO]")
        total_dur = 0.0
        if run.audio:
            total_dur = run.audio.total_duration_seconds
        elif run.script:
            total_dur = run.script.total_duration_seconds
        result = AssemblyResult(
            output_path=output_path,
            duration_seconds=total_dur,
            resolution="1080x1920",
            fps=30,
        )
        run.assembly = result
        stage.status = StageStatus.PASSED
        log.info(f"[assembly] Dry run — {output_path}")
        return result

    if not run.visuals or not run.audio:
        raise ValueError("Need both visuals and audio for assembly")

    # ── Build FFmpeg command ──
    input_args: list[str] = []
    all_filters: list[str] = []
    v_concat_labels: list[str] = []
    a_concat_labels: list[str] = []
    input_idx = 0

    for i, asset in enumerate(run.visuals.assets):
        audio_seg = next(
            (a for a in run.audio.segments if a.scene_number == asset.scene_number), None
        )

        # Get text overlay from script
        text_overlay = ""
        if run.script:
            script_scene = next(
                (s for s in run.script.scenes if s.scene_number == asset.scene_number), None
            )
            if script_scene:
                text_overlay = script_scene.text_overlay or ""

        # Add video/image input
        if asset.asset_type == "image":
            input_args.extend(["-loop", "1", "-t", str(asset.duration_seconds + 1), "-i", asset.file_path])
        else:
            input_args.extend(["-i", asset.file_path])
        video_input_idx = input_idx
        input_idx += 1

        # Add audio input
        audio_input_idx = None
        audio_duration = 0.0
        if audio_seg and Path(audio_seg.file_path).exists():
            input_args.extend(["-i", audio_seg.file_path])
            audio_input_idx = input_idx
            audio_duration = audio_seg.duration_seconds
            input_idx += 1

        filters, v_label, a_label = _build_scene_filter(
            scene_idx=i,
            video_input_idx=video_input_idx,
            audio_input_idx=audio_input_idx,
            asset_type=asset.asset_type,
            video_duration=asset.duration_seconds,
            audio_duration=audio_duration,
            text_overlay=text_overlay,
            channel=run.channel,
        )
        all_filters.extend(filters)
        v_concat_labels.append(v_label)
        a_concat_labels.append(a_label)

    # ── Concatenate all scenes ──
    n = len(run.visuals.assets)
    concat_inputs = "".join(f"{v}{a}" for v, a in zip(v_concat_labels, a_concat_labels))
    all_filters.append(f"{concat_inputs}concat=n={n}:v=1:a=1[outv][outa]")

    # ── Background music mix (optional — skipped if file not found) ──
    music_path = _get_music_path(run.channel)
    if not music_path:
        log.debug(f"[assembly] No background music found for {run.channel.value} — skipping music mix")
    if music_path:
        input_args.extend(["-stream_loop", "-1", "-i", str(music_path)])
        music_idx = input_idx

        # Mix: narration at full volume, music at 15%
        all_filters.append(
            f"[{music_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,"
            f"volume=0.15[bgm]"
        )
        all_filters.append(
            f"[outa][bgm]amix=inputs=2:duration=first:dropout_transition=2[final_audio]"
        )
        audio_map = "[final_audio]"
    else:
        audio_map = "[outa]"

    filter_complex = ";".join(all_filters)

    cmd = [
        "ffmpeg", "-y",
        *input_args,
        "-filter_complex", filter_complex,
        "-map", "[outv]", "-map", audio_map,
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "aac", "-b:a", "192k",
        "-r", "30",
        "-movflags", "+faststart",
        output_path,
    ]

    log.debug(f"FFmpeg command: {' '.join(cmd)}")
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()

    if proc.returncode != 0:
        stage.status = StageStatus.FAILED
        stage.error = stderr.decode()[-500:]
        raise RuntimeError(f"FFmpeg failed: {stderr.decode()[-300:]}")

    # Get file info
    file_size = Path(output_path).stat().st_size

    total_duration = 0.0
    if run.audio:
        total_duration = run.audio.total_duration_seconds
    elif run.script:
        total_duration = run.script.total_duration_seconds

    result = AssemblyResult(
        output_path=output_path,
        duration_seconds=total_duration,
        resolution="1080x1920",
        fps=30,
        file_size_bytes=file_size,
    )
    run.assembly = result
    stage.status = StageStatus.PASSED
    log.info(f"[assembly] Done — {output_path} ({file_size / 1024:.0f} KB)")
    return result
