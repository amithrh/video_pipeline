"""Stage 1: Script Generation — write the script with research context, then cross-review.

Injects channel-specific context:
- Unknown Facts: premise engine (proven structures, hooks, realism techniques)
- Series: series continuity (previous episode recap, genre templates, character anchors)
"""

from __future__ import annotations

import json

from video_pipeline.channels import ChannelProfile, get_channel_profile
from video_pipeline.log import get_logger
from video_pipeline.models import Channel, PipelineRun, ReviewResult, Script, ScriptScene, StageStatus
from video_pipeline.prompts.templates import get_system_prompt, get_review_rubric
from video_pipeline.providers.base import LLMProvider
from video_pipeline.stages.cross_reviewer import cross_review

log = get_logger(__name__)


def _build_unknown_facts_context(run: PipelineRun) -> str:
    """Build premise engine context for Unknown Facts channel."""
    from video_pipeline.prompts.premise_engine import build_premise_context
    return "\n\n" + build_premise_context()


def _build_series_context(run: PipelineRun) -> str:
    """Build series continuity context if a series_id is attached."""
    if not run.series_id:
        return ""

    try:
        from video_pipeline.series import load_series, get_genre_template
        series = load_series(run.series_id)
        genre_tmpl = get_genre_template(series.genre)

        parts = [
            f"\nSERIES CONTEXT:",
            f"Series: {series.title}",
            f"Genre: {series.genre.value}",
            f"Premise: {series.premise}",
            f"Episode: {series.next_episode_number} of {series.total_planned_episodes}",
            f"Visual tone: {genre_tmpl['visual_tone']}",
            f"Reference directors: {', '.join(genre_tmpl.get('reference_directors', []))}",
        ]

        # Episode structure
        structure = genre_tmpl.get("episode_structure", [])
        if structure:
            parts.append(f"\nEPISODE STRUCTURE:")
            for step in structure:
                parts.append(f"  - {step}")

        # Cliffhanger options
        cliffhangers = genre_tmpl.get("cliffhanger_types", [])
        if cliffhangers:
            parts.append(f"\nCLIFFHANGER OPTIONS (choose one):")
            for c in cliffhangers:
                parts.append(f"  - {c}")

        # Previous episodes recap
        recap = series.get_recap(max_episodes=2)
        if recap:
            parts.append(f"\nPREVIOUS EPISODES (maintain continuity):\n{recap}")

        # Active plot threads
        if series.active_plot_threads:
            parts.append(f"\nACTIVE PLOT THREADS (address or advance):")
            for t in series.active_plot_threads:
                parts.append(f"  - {t}")

        # Character anchors from visual bible
        if series.visual_bible and series.visual_bible.characters:
            parts.append(f"\nESTABLISHED CHARACTERS (use exact descriptions for consistency):")
            for c in series.visual_bible.characters:
                parts.append(f"  - {c.name}: {c.appearance}. Wearing: {c.clothing}. {c.distinguishing_features}")

        # World rules
        if series.world_rules:
            parts.append(f"\nWORLD RULES (do not violate):")
            for r in series.world_rules:
                parts.append(f"  - {r}")

        return "\n".join(parts)
    except FileNotFoundError:
        return ""


def _validate_script_structure(script: Script, profile: ChannelProfile) -> list[str]:
    """Validate structural constraints before sending to reviewer.

    Returns list of error strings. Empty list = valid.
    """
    errors = []
    n = len(script.scenes)
    if n < profile.min_scenes:
        errors.append(f"Too few scenes: {n} (minimum {profile.min_scenes})")
    if n > profile.max_scenes:
        errors.append(f"Too many scenes: {n} (maximum {profile.max_scenes})")

    min_dur, max_dur = profile.target_duration_seconds
    if script.total_duration_seconds < min_dur * 0.5:
        errors.append(f"Duration {script.total_duration_seconds:.0f}s far below minimum {min_dur}s")
    if script.total_duration_seconds > max_dur * 1.5:
        errors.append(f"Duration {script.total_duration_seconds:.0f}s far above maximum {max_dur}s")

    if not script.hook or not script.hook.strip():
        errors.append("Missing hook — first-frame attention grab is required")

    if not script.cta or not script.cta.strip():
        errors.append("Missing CTA — call-to-action is required for engagement")

    for scene in script.scenes:
        if not scene.narration or not scene.narration.strip():
            errors.append(f"Scene {scene.scene_number}: empty narration")
        if not scene.visual_description or not scene.visual_description.strip():
            errors.append(f"Scene {scene.scene_number}: empty visual description")

    return errors


async def generate_script(
    run: PipelineRun,
    generator: LLMProvider,
    reviewer: LLMProvider,
    feedback: str = "",
) -> Script:
    """Generate a script and cross-review it."""
    stage = run.get_stage("script")
    stage.status = StageStatus.RUNNING
    stage.attempts += 1

    profile = get_channel_profile(run.channel)
    research = run.research

    # Build research context
    research_context = ""
    if research:
        research_context = f"""
RESEARCH INSIGHTS:
- Trends: {', '.join(research.trends[:5])}
- Best hooks: {', '.join(research.hooks[:3])}
- Audience: {research.audience_notes}
- Style: {research.style_notes}"""

    # Channel-specific context
    channel_context = ""
    if run.channel == Channel.UNKNOWN_FACTS:
        channel_context = _build_unknown_facts_context(run)
    elif run.channel == Channel.SERIES:
        channel_context = _build_series_context(run)

    feedback_section = ""
    if feedback:
        feedback_section = f"\n\nPREVIOUS REVIEW FEEDBACK (address these issues):\n{feedback}"

    prompt = f"""Write a script for a short-form video (Instagram Reel / YouTube Short).

CHANNEL: {profile.display_name}
THEME: {run.theme}
TONE: {profile.tone}
PACING: {profile.pacing}
HOOK STYLE: {profile.hook_style}
TARGET DURATION: {profile.target_duration_seconds[0]}-{profile.target_duration_seconds[1]} seconds
{research_context}{channel_context}{feedback_section}

Write 3-5 scenes. Each scene needs:
1. Narration text (what the narrator says)
2. A DETAILED visual description for AI video generation that includes:
   - Shot type (extreme close-up, close-up, medium, wide, POV, overhead)
   - Camera movement (static, slow push-in, pull-back, tracking, handheld)
   - Lighting (natural, dramatic, chiaroscuro, practical sources)
   - Specific subjects with detailed appearances (for character consistency)
   - Composition guidance (rule of thirds, centered, negative space)
3. Text overlay (if any)
4. Characters present in this scene (by name)
5. Key objects/props present

The hook must appear in the first 2 seconds.

Return JSON:
{{
    "title": "<catchy title>",
    "hook": "<the opening hook line>",
    "scenes": [
        {{
            "scene_number": 1,
            "duration_seconds": <float>,
            "narration": "<what the narrator says>",
            "visual_description": "<DETAILED visual prompt: shot type, camera, lighting, subjects, composition>",
            "text_overlay": "<text shown on screen, if any>",
            "music_cue": "<mood/style>",
            "characters_present": ["<character name>"],
            "objects_present": ["<key prop>"]
        }}
    ],
    "cta": "<call to action>",
    "tone": "<actual tone achieved>"
}}"""

    data, cost = await generator.generate_json(
        prompt,
        system=get_system_prompt(run.channel),
    )
    run.add_cost(cost)

    # Normalize LLM nulls to defaults before Pydantic validation
    raw_scenes = data.get("scenes", [])
    for s in raw_scenes:
        # str fields that LLM may return as null
        for str_field in ("text_overlay", "music_cue", "narration", "visual_description"):
            if s.get(str_field) is None:
                s[str_field] = ""
        # list fields that LLM may return as null
        for list_field in ("characters_present", "objects_present"):
            if not isinstance(s.get(list_field), list):
                s[list_field] = []
        # Ensure required numeric fields exist
        if s.get("scene_number") is None:
            s["scene_number"] = raw_scenes.index(s) + 1
        if s.get("duration_seconds") is None:
            s["duration_seconds"] = 5.0
    scenes = [ScriptScene(**s) for s in raw_scenes]
    script = Script(
        title=data.get("title", "Untitled"),
        hook=data.get("hook", ""),
        scenes=scenes,
        cta=data.get("cta", ""),
        tone=data.get("tone", ""),
    )
    script.compute_duration()

    # Structural pre-validation — reject without wasting a review call
    structural_errors = _validate_script_structure(script, profile)
    if structural_errors:
        error_msg = "; ".join(structural_errors)
        log.warning(f"[script] Structural validation failed: {error_msg}")
        stage.status = StageStatus.FAILED
        stage.review = ReviewResult(
            reviewer="structural_validator",
            stage="script",
            score=0.0,
            passed=False,
            feedback=f"Script failed structural validation: {error_msg}",
            suggestions=structural_errors,
        )
        return script

    # Cross-review with per-criterion hard gates
    review = await cross_review(
        run=run,
        reviewer=reviewer,
        stage_name="script",
        content=json.dumps(data, indent=2),
        rubric=get_review_rubric("script", run.channel),
        threshold=profile.script_threshold,
        criterion_floors=profile.script_criterion_floors or None,
    )
    stage.review = review

    if review.passed:
        run.script = script
        stage.status = StageStatus.PASSED
        log.info(f"[script] '{script.title}' — {script.total_duration_seconds:.0f}s, {len(scenes)} scenes")
    else:
        stage.status = StageStatus.FAILED
        log.warning(f"[script] Failed review ({review.score:.1f}), feedback: {review.feedback}")

    return script
