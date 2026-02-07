"""Media utilities — ffprobe duration, video info, etc."""

from __future__ import annotations

import asyncio
import json
import subprocess
from pathlib import Path

from video_pipeline.log import get_logger

log = get_logger(__name__)


def get_audio_duration(file_path: str) -> float:
    """Get actual audio duration in seconds using ffprobe."""
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                file_path,
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            data = json.loads(result.stdout)
            duration = float(data["format"]["duration"])
            return duration
    except (KeyError, json.JSONDecodeError, subprocess.TimeoutExpired, FileNotFoundError) as e:
        log.warning(f"ffprobe failed for {file_path}: {e}")

    # Fallback: estimate from file size (rough mp3 estimate at 128kbps)
    try:
        size = Path(file_path).stat().st_size
        return size / (128 * 1000 / 8)  # 128kbps
    except OSError:
        return 0.0


def get_video_duration(file_path: str) -> float:
    """Get actual video duration in seconds using ffprobe."""
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                file_path,
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            data = json.loads(result.stdout)
            return float(data["format"]["duration"])
    except (KeyError, json.JSONDecodeError, subprocess.TimeoutExpired, FileNotFoundError) as e:
        log.warning(f"ffprobe failed for {file_path}: {e}")
    return 0.0


def estimate_duration_from_text(text: str, wpm: float = 150, speed: float = 1.0) -> float:
    """Estimate speech duration from word count. Fallback only."""
    word_count = len(text.split())
    return (word_count / wpm) * 60 / speed
