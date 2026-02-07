"""Series state management — persistence and continuity across episodes."""

from __future__ import annotations

import json
from pathlib import Path

from video_pipeline.log import get_logger
from video_pipeline.models import EpisodeState, SeriesGenre, SeriesState, VisualBible
from video_pipeline.settings import get_settings

log = get_logger(__name__)


def _series_dir() -> Path:
    settings = get_settings()
    d = settings.state_dir / "series"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_series(series: SeriesState) -> Path:
    path = _series_dir() / f"{series.series_id}.json"
    path.write_text(series.model_dump_json(indent=2))
    return path


def load_series(series_id: str) -> SeriesState:
    path = _series_dir() / f"{series_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"No series state for {series_id}")
    return SeriesState.model_validate_json(path.read_text())


def list_series() -> list[SeriesState]:
    series_dir = _series_dir()
    results = []
    for f in sorted(series_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            results.append(SeriesState.model_validate_json(f.read_text()))
        except Exception:
            continue
    return results


def create_series(
    title: str,
    genre: SeriesGenre,
    premise: str,
    total_episodes: int = 5,
) -> SeriesState:
    """Create a new series with initial state."""
    series = SeriesState(
        title=title,
        genre=genre,
        premise=premise,
        total_planned_episodes=total_episodes,
    )
    save_series(series)
    log.info(f"Created series '{title}' ({genre.value}), {total_episodes} episodes planned")
    return series


def add_episode(series: SeriesState, episode: EpisodeState) -> None:
    """Add a completed episode to the series and update continuity state."""
    series.episodes.append(episode)

    # Update active plot threads
    for thread in episode.plot_threads_opened:
        if thread not in series.active_plot_threads:
            series.active_plot_threads.append(thread)
    for thread in episode.plot_threads_resolved:
        if thread in series.active_plot_threads:
            series.active_plot_threads.remove(thread)

    save_series(series)
    log.info(
        f"Added episode {episode.episode_number} to series '{series.title}'. "
        f"Active threads: {len(series.active_plot_threads)}"
    )


# ── Genre-specific templates ──────────────────────────────────────────

GENRE_TEMPLATES = {
    SeriesGenre.THRILLER: {
        "visual_tone": "Fincher-esque: desaturated teal-green shadows, amber practicals, "
                       "high contrast, controlled camera movement",
        "color_palette": {
            "primary": "#1b3a4b",     # dark teal
            "secondary": "#2d2d2d",   # charcoal
            "accent": "#d4a574",      # warm amber
            "shadows": "#0a1628",     # near-black blue
            "highlights": "#c9b99a",  # warm cream
        },
        "lighting": "Low-key lighting, strong key from side, minimal fill. "
                    "Practical sources: desk lamps, phone screens, car headlights.",
        "camera_personality": "Deliberate, controlled. Slow push-ins for tension. "
                              "Static locks for confrontation. Never shaky unless POV-panic.",
        "episode_structure": [
            "Cold open (in medias res, 5-8s)",
            "Title flash (1s)",
            "Rising tension — new information or threat (15-25s)",
            "Twist or escalation (5-10s)",
            "Cliffhanger ending (3-5s)",
        ],
        "cliffhanger_types": [
            "Reveal: character sees something we can't",
            "Betrayal: trusted ally's true nature exposed",
            "Danger: protagonist in immediate physical peril",
            "Mystery: new evidence contradicts everything",
            "Time pressure: deadline announced, clock starts",
        ],
        "reference_directors": ["David Fincher", "Denis Villeneuve", "Sicario", "Zodiac"],
    },
    SeriesGenre.HORROR: {
        "visual_tone": "Ari Aster meets James Wan: lingering wide shots, sudden close-ups, "
                       "desaturated with single accent color, shadow dominance",
        "color_palette": {
            "primary": "#1a1a1a",     # near black
            "secondary": "#2b1d0e",   # dark brown
            "accent": "#8b0000",      # dark red
            "shadows": "#050505",     # void black
            "highlights": "#d4c5a9",  # sickly warm
        },
        "lighting": "Motivated practicals only — flashlights, candles, phone screens. "
                    "Deep shadows with unseen corners. Backlit silhouettes.",
        "camera_personality": "Uncomfortably still, then sudden movement. Long static holds "
                              "that make viewers scan the frame for threats.",
        "episode_structure": [
            "Unsettling cold open — something is wrong (5-8s)",
            "False calm — normalcy with subtle wrongness (10-15s)",
            "Escalation — rules of the threat established (10-15s)",
            "Scare/revelation (5-8s)",
            "Dread ending — worse than expected (5-8s)",
        ],
        "cliffhanger_types": [
            "The threat is closer than we thought",
            "A rule we relied on just broke",
            "Character makes a fatal mistake",
            "Something watching from the background",
            "The 'safe' place is compromised",
        ],
        "reference_directors": ["Ari Aster", "James Wan", "Robert Eggers", "Hereditary", "The Witch"],
    },
    SeriesGenre.MYSTERY: {
        "visual_tone": "Neo-noir procedural: sharp shadows, rain-slicked surfaces, "
                       "warm interior vs cold exterior, evidence macro shots",
        "color_palette": {
            "primary": "#1c2833",     # dark slate
            "secondary": "#2c3e50",   # midnight blue
            "accent": "#e67e22",      # investigation orange
            "shadows": "#0d1117",     # deep navy
            "highlights": "#ecf0f1",  # cool white
        },
        "lighting": "Venetian blind shadows, desk lamp pools, fluorescent interrogation. "
                    "Warm for safe spaces, cold for danger.",
        "camera_personality": "Methodical. Close-ups on clues. Slow reveals. "
                              "Over-shoulder for interrogation. Wide for crime scenes.",
        "episode_structure": [
            "Discovery — body/crime/mystery presented (5-8s)",
            "Investigation — clues gathered, witness (15-20s)",
            "Red herring — false lead explored (10-15s)",
            "Breakthrough — real clue found (5-10s)",
            "New mystery — answer raises bigger question (5-8s)",
        ],
        "cliffhanger_types": [
            "The evidence points to someone trusted",
            "Another victim / the pattern repeats",
            "Key witness disappears or dies",
            "The detective finds they're personally connected",
            "Critical evidence is destroyed or stolen",
        ],
        "reference_directors": ["David Fincher", "Bong Joon-ho", "Se7en", "Memories of Murder"],
    },
    SeriesGenre.PSYCHOLOGICAL: {
        "visual_tone": "Unreliable visual reality: mirrors, reflections, distorted perspectives, "
                       "shifting color grades between reality and perception",
        "color_palette": {
            "primary": "#2d1b69",     # deep purple
            "secondary": "#1a1a2e",   # midnight
            "accent": "#ff6b6b",      # anxious red
            "shadows": "#0f0a1e",     # void purple
            "highlights": "#e8e8e8",  # sterile white
        },
        "lighting": "Fluorescent for clinical spaces. Warm for memory. Cool for present. "
                    "Overexposed for dissociation. Lens flares for confusion.",
        "camera_personality": "Intimate and claustrophobic. Tight close-ups. Slow zoom. "
                              "Mirror/reflection shots. Dutch angles for instability.",
        "episode_structure": [
            "Disorienting open — is this real? (5-8s)",
            "Establish 'normal' perspective (10-15s)",
            "Cracks appear — inconsistencies (10-15s)",
            "Reality fracture — what's true? (5-10s)",
            "New baseline — but trust is broken (5-8s)",
        ],
        "cliffhanger_types": [
            "Was that scene real or imagined?",
            "Two contradictory memories of the same event",
            "Character doesn't recognize their own reflection",
            "Evidence that the protagonist is the villain",
            "Time jump — how much time has passed?",
        ],
        "reference_directors": ["Christopher Nolan", "Park Chan-wook", "Darren Aronofsky", "Black Swan"],
    },
    SeriesGenre.CRIME: {
        "visual_tone": "Gritty realism: handheld energy, surveillance footage texture, "
                       "split-screen for parallel action, urban night lighting",
        "color_palette": {
            "primary": "#2c2c2c",     # urban grey
            "secondary": "#1a3c34",   # dirty green
            "accent": "#ffd700",      # money gold
            "shadows": "#0d0d0d",     # deep shadow
            "highlights": "#b8b8b8",  # concrete grey
        },
        "lighting": "Sodium vapor street lights (orange). Fluorescent office (green). "
                    "Neon bar signs. Car headlights through rain.",
        "camera_personality": "Energetic handheld for heists/chases. Locked off for planning. "
                              "Surveillance-style overhead for reveals.",
        "episode_structure": [
            "The job/crime in progress or aftermath (5-8s)",
            "Flashback — the plan / how we got here (15-20s)",
            "Complication — plan goes wrong (10-15s)",
            "Improvisation — character adapts (5-10s)",
            "Double-cross or new threat (5-8s)",
        ],
        "cliffhanger_types": [
            "The getaway car isn't there",
            "Inside man switches sides",
            "Police arrive earlier than expected",
            "The score is different than promised",
            "Someone from the crew goes missing",
        ],
        "reference_directors": ["Michael Mann", "Stefano Sollima", "Heat", "Sicario", "Gomorrah"],
    },
    SeriesGenre.DRAMA: {
        "visual_tone": "Intimate naturalism: golden hour warmth, close portraiture, "
                       "shallow focus on emotions, environmental storytelling",
        "color_palette": {
            "primary": "#3d2b1f",     # warm earth
            "secondary": "#4a6741",   # muted green
            "accent": "#c0392b",      # emotional red
            "shadows": "#1a1008",     # dark wood
            "highlights": "#f5e6cc",  # warm light
        },
        "lighting": "Natural light preference. Golden hour. Window light for interiors. "
                    "Practical lamps for warmth. Cool blue for isolation.",
        "camera_personality": "Patient and observational. Long takes on faces. "
                              "Slow dolly for emotional moments. Wide for loneliness.",
        "episode_structure": [
            "Emotional hook — character in crisis (5-8s)",
            "Context — what led here (15-20s)",
            "Confrontation — the difficult conversation/choice (10-15s)",
            "Consequence — the weight of decisions (5-10s)",
            "Quiet ending — unresolved or bittersweet (5-8s)",
        ],
        "cliffhanger_types": [
            "Character makes an irreversible choice",
            "Truth comes out at the worst moment",
            "Someone leaves — will they come back?",
            "A letter/message changes everything",
            "Parallel storylines finally collide",
        ],
        "reference_directors": ["Barry Jenkins", "Chloe Zhao", "Moonlight", "Nomadland"],
    },
    SeriesGenre.SCI_FI: {
        "visual_tone": "Blade Runner meets Ex Machina: neon-lit dystopia or sterile future, "
                       "holographic UI overlays, atmospheric haze",
        "color_palette": {
            "primary": "#0a192f",     # space navy
            "secondary": "#172a45",   # deep blue
            "accent": "#64ffda",      # neon cyan
            "shadows": "#020c1b",     # void
            "highlights": "#ccd6f6",  # ice blue
        },
        "lighting": "Neon rim lights (cyan, magenta). Holographic blue glow. "
                    "Sterile white for labs. Red emergency lighting.",
        "camera_personality": "Clean and precise for tech. Handheld for human moments. "
                              "Slow tracking for reveal of scale. Close-up for interface.",
        "episode_structure": [
            "World-building hook — future tech or alien detail (5-8s)",
            "Human story — relatable conflict in unfamiliar world (15-20s)",
            "Technology/science complication (10-15s)",
            "Discovery — changes understanding of the world (5-10s)",
            "Paradigm shift ending (5-8s)",
        ],
        "cliffhanger_types": [
            "The AI/system is sentient",
            "Earth receives a signal",
            "Character discovers they're not human",
            "The 'safe' technology has a fatal flaw",
            "Time paradox: future self sends a warning",
        ],
        "reference_directors": ["Denis Villeneuve", "Ridley Scott", "Alex Garland", "Blade Runner 2049"],
    },
}


def get_genre_template(genre: SeriesGenre) -> dict:
    return GENRE_TEMPLATES.get(genre, GENRE_TEMPLATES[SeriesGenre.THRILLER])
