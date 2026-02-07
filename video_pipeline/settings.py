"""Central configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}

    # API Keys
    gemini_api_key: str = ""
    elevenlabs_api_key: str = ""
    hume_api_key: str = ""

    # Provider defaults
    llm_generator: str = "gemini"
    llm_reviewer: str = "gemini"
    default_tts_provider: str = "elevenlabs"
    default_video_provider: str = "veo"
    default_image_provider: str = "imagen"

    # Paths
    project_root: Path = Field(default_factory=lambda: Path(__file__).resolve().parent.parent)

    @property
    def output_dir(self) -> Path:
        return self.project_root / "output"

    @property
    def drafts_dir(self) -> Path:
        return self.output_dir / "drafts"

    @property
    def logs_dir(self) -> Path:
        return self.output_dir / "logs"

    @property
    def state_dir(self) -> Path:
        return self.project_root / "state"

    @property
    def templates_dir(self) -> Path:
        return self.project_root / "templates"

    # Pipeline settings
    max_retries: int = 2
    review_threshold: float = 7.0  # minimum score to pass cross-review (out of 10)
    dry_run: bool = False


def get_settings() -> Settings:
    return Settings()
