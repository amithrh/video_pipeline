"""Hume AI TTS provider."""

from __future__ import annotations

from pathlib import Path

import httpx

from video_pipeline.cost import estimate_tts_cost
from video_pipeline.log import get_logger
from video_pipeline.media import get_audio_duration, estimate_duration_from_text
from video_pipeline.models import CostEntry
from video_pipeline.providers.base import TTSProvider

log = get_logger(__name__)

API_BASE = "https://api.hume.ai/v0/tts"


class HumeProvider(TTSProvider):
    name = "hume"

    def __init__(self, api_key: str):
        self._api_key = api_key

    async def synthesize(
        self, text: str, voice_id: str, output_path: str, speed: float = 1.0
    ) -> tuple[float, CostEntry]:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        async with httpx.AsyncClient(timeout=60) as client:
            payload: dict = {
                "text": text,
                "voice": {"name": voice_id} if voice_id else {},
                "output_format": {"type": "mp3"},
            }
            if speed != 1.0:
                payload["speed"] = speed

            resp = await client.post(
                f"{API_BASE}/file",
                headers={"X-Hume-Api-Key": self._api_key, "Content-Type": "application/json"},
                json=payload,
            )
            resp.raise_for_status()
            Path(output_path).write_bytes(resp.content)

        # Read actual duration from generated file
        duration = get_audio_duration(output_path)
        if duration <= 0:
            duration = estimate_duration_from_text(text, speed=speed)
            log.warning(f"Hume: ffprobe failed, estimated {duration:.1f}s from word count")

        cost = estimate_tts_cost("hume", len(text))
        log.debug(f"Hume: {len(text)} chars, {duration:.1f}s actual, ${cost.cost_usd:.4f}")
        return duration, cost
