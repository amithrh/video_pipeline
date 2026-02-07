"""Google Imagen image generation provider."""

from __future__ import annotations

import asyncio
from pathlib import Path

from google import genai

from video_pipeline.cost import estimate_image_cost
from video_pipeline.log import get_logger
from video_pipeline.models import CostEntry
from video_pipeline.providers.base import ImageProvider

log = get_logger(__name__)


class ImagenProvider(ImageProvider):
    name = "imagen"

    def __init__(self, api_key: str):
        self._client = genai.Client(api_key=api_key)

    async def generate(self, prompt: str, output_path: str, aspect_ratio: str = "9:16") -> CostEntry:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        try:
            resp = await asyncio.to_thread(
                self._client.models.generate_images,
                model="imagen-3.0-generate-002",
                prompt=prompt,
                config=genai.types.GenerateImagesConfig(
                    number_of_images=1,
                    aspect_ratio=aspect_ratio,
                ),
            )
        except Exception as e:
            raise RuntimeError(f"Imagen: failed to generate image: {e}") from e

        if not resp or not resp.generated_images:
            raise RuntimeError("Imagen: API returned no images")

        image = resp.generated_images[0]
        Path(output_path).write_bytes(image.image.image_bytes)

        cost = estimate_image_cost("imagen", 1)
        log.debug(f"Imagen: 1 image, ${cost.cost_usd:.4f}")
        return cost
