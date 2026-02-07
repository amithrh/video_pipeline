"""Abstract base classes for all providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from video_pipeline.models import CostEntry


class LLMProvider(ABC):
    name: str

    @abstractmethod
    async def generate(self, prompt: str, system: str = "", max_tokens: int = 4096) -> tuple[str, CostEntry]:
        """Generate text. Returns (text, cost_entry)."""
        ...

    @abstractmethod
    async def generate_json(self, prompt: str, system: str = "", max_tokens: int = 4096) -> tuple[dict, CostEntry]:
        """Generate and parse JSON. Returns (parsed_dict, cost_entry)."""
        ...

    async def generate_json_multimodal(
        self,
        prompt: str,
        files: list[str] | None = None,
        system: str = "",
        max_tokens: int = 4096,
    ) -> tuple[dict, CostEntry]:
        """Generate JSON with multimodal inputs (images, audio, video).

        Default falls back to text-only. Multimodal providers override this.
        Files is a list of local file paths.
        """
        return await self.generate_json(prompt, system=system, max_tokens=max_tokens)


class TTSProvider(ABC):
    name: str

    @abstractmethod
    async def synthesize(
        self, text: str, voice_id: str, output_path: str, speed: float = 1.0
    ) -> tuple[float, CostEntry]:
        """Synthesize speech. Returns (duration_seconds, cost_entry)."""
        ...


class VideoProvider(ABC):
    name: str

    @abstractmethod
    async def generate(
        self, prompt: str, duration_seconds: float, output_path: str
    ) -> CostEntry:
        """Generate video clip. Returns cost_entry."""
        ...


class ImageProvider(ABC):
    name: str

    @abstractmethod
    async def generate(self, prompt: str, output_path: str, aspect_ratio: str = "9:16") -> CostEntry:
        """Generate image. Returns cost_entry."""
        ...
