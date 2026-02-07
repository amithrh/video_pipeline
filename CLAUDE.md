# Video Pipeline — Project Instructions

## What This Is
Automated pipeline that takes a theme/topic and produces Instagram Reels & YouTube Shorts across 3 channels. Emphasizes deep research, visual consistency, and cross-review at every stage.

## Channels
1. **Unknown Facts** (`unknown_facts`) — Viral facts, dramatic narration. Inspired by Ridddle, Be Amazed, FactVerse, Factnomenal.
2. **AI News** (`ai_news`) — AI tools, tutorials, news in bite-sized format.
3. **Series** (`series`) — Episodic Netflix-style thriller/drama shorts. Visual style references: David Fincher, Denis Villeneuve, Ari Aster.

## Pipeline: 8 Stages

```
Theme Input
    ↓
[Stage 0: Research]        — Research what works for this theme/channel (Gemini)
    ↓
[Stage 1: Script]          — Generate script with research context → Cross-review (Gemini)
    ↓
[Stage 2: Visual Bible]    — Lock visual consistency: characters, colors (hex), lighting, objects, environments
    ↓
[Stage 3: Cinematography]  — Shot-by-shot camera plan: shot type, movement, focal length, DoF, composition
    ↓
[Stage 4: Audio]           — ElevenLabs TTS per scene with channel-specific voice
    ↓
[Stage 5: Visuals]         — Google Veo video clips (>3s) or Imagen images (≤3s) per scene
                             Visual bible + cinematography injected into every prompt
    ↓
[Stage 6: Assembly]        — FFmpeg compose all clips + audio → single 1080x1920 mp4
    ↓
[Stage 7: Export]          — Platform-specific outputs (Reels, Shorts) + captions/hashtags
```

## Architecture

- **Gemini does everything** — generation, cross-review, export captions. Single `GEMINI_API_KEY`.
- **No Anthropic key needed** — Claude Code (the developer) handles any Claude-related work interactively.
- **JSON state files** on disk (no database). Pydantic models throughout.
- **Dry-run mode** uses mock providers in `providers/dry.py` — no API calls.
- **Cross-review**: content scored against channel-specific rubrics, must pass threshold to proceed.
- **Retry logic**: failed stages retry up to `max_retries` (default 2) with review feedback injected.

## API Keys & Providers

All keys in `.env` (copied from StoryVerse):

| Key | Provider | Used For |
|-----|----------|----------|
| `GEMINI_API_KEY` | Google | Gemini LLM (script/bible/cine/review/export), Veo (video), Imagen (images) |
| `ELEVENLABS_API_KEY` | ElevenLabs | TTS narration per scene |
| `HUME_API_KEY` | Hume AI | Alternative TTS (not default) |

## Voice IDs (ElevenLabs)

| Channel | Voice | ID | Style | Speed |
|---------|-------|----|-------|-------|
| Unknown Facts | Deep Powerful Male | `VR6AewLTigWG4xSOukaG` | Dramatic | 1.1x |
| AI News | Warm Narrator Male | `21m00Tcm4TlvDq8ikWAM` | Conversational | 1.0x |
| Series | Brian (deep, resonant) | `nPczCjzI2devNBz1zQrb` | Cinematic thriller | 0.95x |

## Key Files

### Core
- `video_pipeline/orchestrator.py` — main pipeline engine, 8-stage execution with retry
- `video_pipeline/models.py` — all pydantic data models (Script, VisualBible, CinematographyPlan, Series, etc.)
- `video_pipeline/channels.py` — channel profiles with voice, visual style, thresholds
- `video_pipeline/settings.py` — pydantic-settings config from `.env`
- `video_pipeline/state.py` — JSON state persistence (save/load runs)
- `video_pipeline/cost.py` — cost tracking per provider

### Stages
- `stages/research.py` — theme research via LLM
- `stages/script.py` — script generation + cross-review. Injects premise engine (unknown_facts) or series context.
- `stages/visual_bible.py` — generates locked visual reference (characters, palette, lighting, environments, objects)
- `stages/cinematography.py` — shot-by-shot camera plan with channel-specific shot vocabularies
- `stages/audio.py` — TTS per scene using channel voice profile
- `stages/visuals.py` — video/image generation. Layers: scene description + visual bible + cinematography + style
- `stages/assembler.py` — FFmpeg composition
- `stages/exporter.py` — platform-specific exports
- `stages/cross_reviewer.py` — LLM scores content against rubric

### Providers
- `providers/llm_gemini.py` — Gemini LLM (`gemini-2.5-flash`)
- `providers/llm_claude.py` — Claude LLM (not used, no key)
- `providers/tts_elevenlabs.py` — ElevenLabs TTS (`eleven_multilingual_v2`)
- `providers/tts_hume.py` — Hume TTS (alternative)
- `providers/video_veo.py` — Google Veo (`veo-2.0-generate-001`, 5-8s clips, 9:16)
- `providers/image_imagen.py` — Google Imagen (`imagen-3.0-generate-002`)
- `providers/dry.py` — mock providers for dry-run testing
- `providers/registry.py` — factory functions for provider instantiation

### Prompts & Research
- `prompts/templates.py` — channel-specific system prompts and review rubrics
- `prompts/premise_engine.py` — Unknown Facts: 7 premise structures, 12 hook formulas, 7 realism techniques, color profiles, pacing rules, transitions, text overlay styles
- `video_pipeline/series.py` — series state management, 7 genre templates (thriller, horror, mystery, psychological, crime, drama, sci_fi) with hex palettes, director references, cliffhanger formulas

### CLI
- `scripts/generate.py` — main entry: `--channel`, `--theme`, `--dry-run`, `--script-only`, `--series-id`
- `scripts/batch.py` — batch generation from JSON
- `scripts/status.py` — view run statuses
- `scripts/review_queue.py` — review pending runs

## Visual Consistency System

The **Visual Bible** (generated after script, before visuals) locks:
- **Characters**: exact appearance, clothing, distinguishing features, color associations
- **Color Palette**: hex codes for primary, secondary, accent, shadows, highlights
- **Lighting**: key/fill/mood/time-of-day/practical sources
- **Environments**: architecture, weather, textures, color temperature
- **Objects**: material, color, size, condition
- **Negative prompt**: what to avoid (cartoon, anime, etc.)

This gets injected into EVERY scene's visual generation prompt.

## Cinematography System

Channel-specific shot vocabularies in `SHOT_VOCABULARY`:
- **Unknown Facts**: documentary-style (establishing wides, push-in close-ups, overhead, POV, Ken Burns, data overlays)
- **AI News**: clean tech (medium presenter, screen recordings, split-screen, product close-ups)
- **Series**: cinematic thriller (ECU for tension, dutch angles, low angles, silhouettes, dolly forward, handheld panic)

Narrative beat assignments in `NARRATIVE_BEAT_SHOTS` map story beats (hook, reveal, tension, action, resolution, cliffhanger) to specific camera setups.

## Unknown Facts — Premise Engine

7 proven viral structures: impossible_scale, what_would_happen, things_youre_doing_wrong, hidden_truth, countdown, this_exists, micro_story

12 hook formulas with timing: Bold False Assumption, Impossible Statistic, Forbidden Knowledge, Instant Jeopardy, Point of No Return, Question You Never Asked, Direct Challenge, Reveal Tease, Time Bomb, What If, Sensory Trigger, Micro-Story

Realism techniques with prompt injections: documentary_framing, ken_burns, archival_aesthetic, data_overlay, impossible_witness, scale_comparison, scientific_visualization

## Series — Genre Templates

7 genres, each with: visual_tone, color_palette (hex codes), lighting, camera_personality, episode_structure, cliffhanger_types, reference_directors.

5 cliffhanger formulas: Revelation Freeze, Inversion, The Arrival, The Choice, The Timer.

Series state tracks: episodes, active plot threads, world rules, character anchors, visual bible persistence across episodes.

## Thresholds

| Channel | Script Review Threshold |
|---------|------------------------|
| Unknown Facts | 7.5 |
| AI News | 7.0 |
| Series | 8.0 |

## CLI Commands

```bash
# Dry run (no API calls)
python scripts/generate.py --channel unknown_facts --theme "brave dog" --dry-run
python scripts/generate.py --channel unknown_facts --theme "brave dog" --dry-run --script-only

# Real run
python scripts/generate.py --channel unknown_facts --theme "brave dog"
python scripts/generate.py --channel series --theme "the vanishing witness" --series-id abc123

# Utilities
python scripts/status.py
python scripts/review_queue.py
python scripts/batch.py --input batch.json --dry-run
```

## Gotchas

- **Dry mock provider prompt matching order matters**: "rubric"/"content to review" → "visual bible" → "cinematographer"/"shot-by-shot" → "write a script"/"write 3-5 scenes" → "research"/"trend" → "caption"/"export" → fallback. Cross-review prompts contain stage names, so review must match first.
- `pyproject.toml` build-backend must be `setuptools.build_meta`
- Veo clips are 5-8 seconds (clamped). Scenes > 3s get video, ≤ 3s get image.
- Visual bible + cinematography are injected into EVERY scene's visual prompt for consistency.
- Series channel uses `--series-id` to maintain continuity across episodes (character anchors, plot threads, world rules).
