"""Provider registry — instantiate providers from settings."""

from __future__ import annotations

import os
from functools import lru_cache

from video_pipeline.settings import get_settings
from video_pipeline.providers.base import LLMProvider, TTSProvider, VideoProvider, ImageProvider


def get_llm(name: str | None = None, role: str = "generator") -> LLMProvider:
    """Get an LLM provider by name or role ('generator'/'reviewer')."""
    settings = get_settings()
    if name is None:
        name = settings.llm_generator if role == "generator" else settings.llm_reviewer

    if name == "claude":
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not api_key:
            raise ValueError("Claude provider requires ANTHROPIC_API_KEY environment variable")
        from video_pipeline.providers.llm_claude import ClaudeProvider
        return ClaudeProvider(api_key=api_key)
    elif name == "gemini":
        from video_pipeline.providers.llm_gemini import GeminiProvider
        return GeminiProvider(api_key=settings.gemini_api_key)
    else:
        raise ValueError(f"Unknown LLM provider: {name}")


def get_tts(name: str | None = None) -> TTSProvider:
    settings = get_settings()
    name = name or settings.default_tts_provider

    if name == "elevenlabs":
        from video_pipeline.providers.tts_elevenlabs import ElevenLabsProvider
        return ElevenLabsProvider(api_key=settings.elevenlabs_api_key)
    elif name == "hume":
        from video_pipeline.providers.tts_hume import HumeProvider
        return HumeProvider(api_key=settings.hume_api_key)
    else:
        raise ValueError(f"Unknown TTS provider: {name}")


def get_video(name: str | None = None) -> VideoProvider:
    settings = get_settings()
    name = name or settings.default_video_provider

    if name == "veo":
        from video_pipeline.providers.video_veo import VeoProvider
        return VeoProvider(api_key=settings.gemini_api_key)
    else:
        raise ValueError(f"Unknown video provider: {name}")


def get_image(name: str | None = None) -> ImageProvider:
    settings = get_settings()
    name = name or settings.default_image_provider

    if name == "imagen":
        from video_pipeline.providers.image_imagen import ImagenProvider
        return ImagenProvider(api_key=settings.gemini_api_key)
    else:
        raise ValueError(f"Unknown image provider: {name}")
