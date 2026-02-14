"""Pydantic data models for the entire pipeline."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


# ── Enums ──────────────────────────────────────────────────────────────

class Channel(str, Enum):
    UNKNOWN_FACTS = "unknown_facts"
    AI_NEWS = "ai_news"
    SERIES = "series"


class StageStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"


class PipelineStatus(str, Enum):
    CREATED = "created"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class Platform(str, Enum):
    INSTAGRAM_REELS = "instagram_reels"
    YOUTUBE_SHORTS = "youtube_shorts"


# ── Cost Tracking ──────────────────────────────────────────────────────

class CostEntry(BaseModel):
    provider: str
    operation: str
    input_units: float = 0.0
    output_units: float = 0.0
    cost_usd: float = 0.0
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# ── Review ─────────────────────────────────────────────────────────────

class ReviewResult(BaseModel):
    reviewer: str  # e.g. "gemini", "claude"
    stage: str
    score: float  # 0-10
    passed: bool
    feedback: str
    suggestions: list[str] = []
    rubric_scores: dict[str, float] = {}  # e.g. {"hook": 8, "pacing": 7}


# ── Research ───────────────────────────────────────────────────────────

class ResearchInsight(BaseModel):
    source: str
    insight: str
    relevance: float = 0.0  # 0-1


class ThemeResearch(BaseModel):
    theme: str
    channel: Channel
    trends: list[str] = []
    hooks: list[str] = []
    audience_notes: str = ""
    style_notes: str = ""
    insights: list[ResearchInsight] = []
    raw_research: str = ""


# ── Visual Bible (cross-scene consistency) ─────────────────────────────

class CharacterProfile(BaseModel):
    """Locked character description for consistent generation across scenes."""
    name: str
    appearance: str  # detailed physical description: hair, build, skin, age
    clothing: str  # what they wear throughout
    distinguishing_features: str = ""  # scars, glasses, tattoos
    color_associations: list[str] = []  # hex colors linked to this character


class ObjectProfile(BaseModel):
    """Key prop/item that must look consistent across scenes."""
    name: str
    description: str  # material, color, size, condition
    first_scene: int = 1


class ColorPalette(BaseModel):
    """Locked color palette for cross-scene visual coherence."""
    primary: str = "#1a1a2e"       # dominant mood color
    secondary: str = "#16213e"     # supporting color
    accent: str = "#e94560"        # highlight / pop color
    shadows: str = "#0f0f1a"       # shadow tone
    highlights: str = "#f5f5dc"    # highlight tone
    description: str = ""          # e.g. "dark teal + crimson noir"


class LightingSetup(BaseModel):
    """Locked lighting direction for the entire run."""
    key_light: str = "soft overhead, slightly left"
    fill_light: str = "minimal, 2-stop under key"
    mood: str = "dramatic chiaroscuro"
    time_of_day: str = "night"
    practical_sources: str = ""  # e.g. "neon signs", "firelight"


class EnvironmentProfile(BaseModel):
    """Locked setting/location description."""
    name: str
    description: str  # detailed setting: architecture, weather, era
    color_temperature: str = "cool"  # "warm", "cool", "neutral"
    texture_notes: str = ""  # e.g. "wet pavement, rust, peeling paint"


class VisualBible(BaseModel):
    """Complete visual reference document for a pipeline run.
    Generated once after script, injected into every scene's visual prompt.
    """
    overall_style: str = ""  # e.g. "Fincher-esque dark procedural"
    reference_directors: list[str] = []  # visual tone references
    color_palette: ColorPalette = Field(default_factory=ColorPalette)
    lighting: LightingSetup = Field(default_factory=LightingSetup)
    characters: list[CharacterProfile] = []
    objects: list[ObjectProfile] = []
    environments: list[EnvironmentProfile] = []
    texture_keywords: list[str] = []  # e.g. ["film grain", "lens flare"]
    negative_prompt: str = ""  # what to avoid: "cartoon, anime, bright"


# ── Cinematography ────────────────────────────────────────────────────

class ShotDirection(BaseModel):
    """Camera direction for a single scene."""
    scene_number: int
    shot_type: str  # "extreme_close_up", "close_up", "medium", "wide", "establishing", "pov", "overhead"
    camera_movement: str = "static"  # "static", "slow_push_in", "pull_back", "pan_left", "tracking", "handheld"
    camera_angle: str = "eye_level"  # "eye_level", "low_angle", "high_angle", "dutch_angle", "birds_eye"
    focal_length: str = "50mm"  # lens equivalent
    depth_of_field: str = "shallow"  # "shallow", "deep", "rack_focus"
    composition: str = ""  # "rule of thirds", "centered", "leading lines", "framed"
    transition_in: str = "cut"  # "cut", "dissolve", "fade_from_black", "whip_pan", "match_cut"
    transition_out: str = "cut"


class CinematographyPlan(BaseModel):
    """Shot-by-shot camera plan for the entire video."""
    shots: list[ShotDirection] = []
    overall_movement_style: str = ""  # "mostly static with deliberate pushes"
    editing_rhythm: str = ""  # "quick cuts every 2-3 seconds" vs "long takes"


# ── Series Continuity ─────────────────────────────────────────────────

class SeriesGenre(str, Enum):
    THRILLER = "thriller"
    HORROR = "horror"
    MYSTERY = "mystery"
    PSYCHOLOGICAL = "psychological"
    CRIME = "crime"
    DRAMA = "drama"
    SCI_FI = "sci_fi"


class EpisodeState(BaseModel):
    """Tracking state for a single episode within a series."""
    episode_number: int
    run_id: str  # links to PipelineRun
    title: str = ""
    synopsis: str = ""
    cliffhanger: str = ""  # how this episode ends
    plot_threads_opened: list[str] = []
    plot_threads_resolved: list[str] = []
    characters_introduced: list[str] = []
    key_events: list[str] = []


class SeriesState(BaseModel):
    """Persistent state for an episodic series across multiple runs."""
    series_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    title: str = ""
    genre: SeriesGenre = SeriesGenre.THRILLER
    premise: str = ""
    total_planned_episodes: int = 5
    episodes: list[EpisodeState] = []

    # Persistent character & world state
    visual_bible: VisualBible = Field(default_factory=VisualBible)
    active_plot_threads: list[str] = []
    world_rules: list[str] = []  # e.g. "the detective doesn't know the killer's identity yet"

    @property
    def next_episode_number(self) -> int:
        return len(self.episodes) + 1

    @property
    def is_complete(self) -> bool:
        return len(self.episodes) >= self.total_planned_episodes

    def get_recap(self, max_episodes: int = 3) -> str:
        """Generate a recap of recent episodes for context."""
        recent = self.episodes[-max_episodes:]
        if not recent:
            return ""
        lines = []
        for ep in recent:
            lines.append(f"Episode {ep.episode_number}: {ep.title}")
            lines.append(f"  Synopsis: {ep.synopsis}")
            if ep.cliffhanger:
                lines.append(f"  Ended with: {ep.cliffhanger}")
        return "\n".join(lines)


# ── Script ─────────────────────────────────────────────────────────────

class ScriptScene(BaseModel):
    scene_number: int
    duration_seconds: float
    narration: str
    visual_description: str
    text_overlay: str = ""
    music_cue: str = ""
    # Cinematography (populated by cinematography planner)
    shot_direction: ShotDirection | None = None
    # Characters present in this scene (for consistency tracking)
    characters_present: list[str] = []
    objects_present: list[str] = []


class Script(BaseModel):
    title: str
    hook: str
    scenes: list[ScriptScene]
    cta: str = ""
    total_duration_seconds: float = 0.0
    tone: str = ""
    target_platform: Platform = Platform.INSTAGRAM_REELS

    def compute_duration(self) -> float:
        self.total_duration_seconds = sum(s.duration_seconds for s in self.scenes)
        return self.total_duration_seconds


# ── Audio ──────────────────────────────────────────────────────────────

class AudioSegment(BaseModel):
    scene_number: int
    file_path: str = ""
    duration_seconds: float = 0.0
    voice_id: str = ""
    provider: str = ""


class AudioResult(BaseModel):
    segments: list[AudioSegment] = []
    background_music_path: str = ""
    total_duration_seconds: float = 0.0


# ── Visuals ────────────────────────────────────────────────────────────

class VisualAsset(BaseModel):
    scene_number: int
    asset_type: str  # "video", "image"
    file_path: str = ""
    duration_seconds: float = 0.0
    provider: str = ""
    prompt_used: str = ""


class VisualResult(BaseModel):
    assets: list[VisualAsset] = []


# ── Assembly ───────────────────────────────────────────────────────────

class AssemblyResult(BaseModel):
    output_path: str = ""
    duration_seconds: float = 0.0
    resolution: str = "1080x1920"
    fps: int = 30
    file_size_bytes: int = 0


# ── Export ─────────────────────────────────────────────────────────────

class ExportResult(BaseModel):
    platform: Platform
    file_path: str = ""
    thumbnail_path: str = ""
    caption: str = ""
    hashtags: list[str] = []
    file_size_bytes: int = 0


# ── Stage State ────────────────────────────────────────────────────────

class StageState(BaseModel):
    name: str
    status: StageStatus = StageStatus.PENDING
    started_at: datetime | None = None
    completed_at: datetime | None = None
    attempts: int = 0
    review: ReviewResult | None = None
    error: str | None = None


# ── Pipeline Run (top-level state) ────────────────────────────────────

class PipelineRun(BaseModel):
    run_id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    channel: Channel
    theme: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

    # Stage outputs
    research: ThemeResearch | None = None
    visual_bible: VisualBible | None = None
    cinematography: CinematographyPlan | None = None
    script: Script | None = None
    audio: AudioResult | None = None
    visuals: VisualResult | None = None
    assembly: AssemblyResult | None = None
    exports: list[ExportResult] = []

    # Series continuity
    series_id: str | None = None  # links to a SeriesState on disk

    # Stage tracking
    stages: dict[str, StageState] = {}
    costs: list[CostEntry] = []
    total_cost_usd: float = 0.0

    # Meta
    dry_run: bool = False
    status: PipelineStatus = PipelineStatus.CREATED

    def add_cost(self, entry: CostEntry) -> None:
        self.costs.append(entry)
        self.total_cost_usd = sum(c.cost_usd for c in self.costs)

    def get_stage(self, name: str) -> StageState:
        if name not in self.stages:
            self.stages[name] = StageState(name=name)
        return self.stages[name]
