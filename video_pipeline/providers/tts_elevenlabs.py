"""ElevenLabs TTS provider."""

from __future__ import annotations

from pathlib import Path

import httpx

from video_pipeline.cost import estimate_tts_cost
from video_pipeline.log import get_logger
from video_pipeline.media import get_audio_duration, estimate_duration_from_text
from video_pipeline.models import CostEntry
from video_pipeline.providers.base import TTSProvider

log = get_logger(__name__)

API_BASE = "https://api.elevenlabs.io/v1"


class ElevenLabsProvider(TTSProvider):
    name = "elevenlabs"

    def __init__(self, api_key: str):
        self._api_key = api_key

    async def synthesize(
        self, text: str, voice_id: str, output_path: str, speed: float = 1.0
    ) -> tuple[float, CostEntry]:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{API_BASE}/text-to-speech/{voice_id}",
                headers={"xi-api-key": self._api_key, "Content-Type": "application/json"},
                json={
                    "text": text,
                    "model_id": "eleven_multilingual_v2",
                    "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "speed": speed},
                },
            )
            resp.raise_for_status()

            Path(output_path).write_bytes(resp.content)

        # Read actual duration from generated file
        duration = get_audio_duration(output_path)
        if duration <= 0:
            duration = estimate_duration_from_text(text, speed=speed)
            log.warning(f"ElevenLabs: ffprobe failed, estimated {duration:.1f}s from word count")

        cost = estimate_tts_cost("elevenlabs", len(text))
        log.debug(f"ElevenLabs: {len(text)} chars, {duration:.1f}s actual, ${cost.cost_usd:.4f}")
        return duration, cost
