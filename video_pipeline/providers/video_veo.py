"""Google Veo video generation provider."""

from __future__ import annotations

import asyncio
import base64
from pathlib import Path

from google import genai

from video_pipeline.cost import estimate_video_cost
from video_pipeline.log import get_logger
from video_pipeline.models import CostEntry
from video_pipeline.providers.base import VideoProvider

log = get_logger(__name__)


class VeoProvider(VideoProvider):
    name = "veo"

    def __init__(self, api_key: str):
        self._client = genai.Client(api_key=api_key)

    async def generate(
        self, prompt: str, duration_seconds: float, output_path: str
    ) -> CostEntry:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        # Veo supports 5-8 second clips
        clip_duration = min(max(int(duration_seconds), 5), 8)

        try:
            op = await asyncio.to_thread(
                self._client.models.generate_videos,
                model="veo-2.0-generate-001",
                prompt=prompt,
                config=genai.types.GenerateVideosConfig(
                    aspect_ratio="9:16",
                    number_of_videos=1,
                    duration_seconds=clip_duration,
                ),
            )
        except Exception as e:
            raise RuntimeError(f"Veo: failed to start generation: {e}") from e

        # Poll for completion with timeout
        max_polls = 60  # 5 minutes max (60 * 5s)
        polls = 0
        while not op.done:
            polls += 1
            if polls > max_polls:
                raise RuntimeError(f"Veo: generation timed out after {max_polls * 5}s")
            await asyncio.sleep(5)
            op = await asyncio.to_thread(
                self._client.operations.get,
                operation=op,
            )

        if not op.response or not op.response.generated_videos:
            raise RuntimeError("Veo: operation completed but no video was generated")

        video = op.response.generated_videos[0]
        video_data = await asyncio.to_thread(
            self._client.files.download,
            file=video.video,
        )
        Path(output_path).write_bytes(video_data)

        cost = estimate_video_cost("veo", clip_duration)
        log.debug(f"Veo: {clip_duration}s clip, ${cost.cost_usd:.4f}")
        return cost
