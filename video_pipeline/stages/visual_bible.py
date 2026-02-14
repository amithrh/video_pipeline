"""Visual Bible Generator — creates a locked visual reference document after script.

The visual bible ensures cross-scene consistency by extracting and locking:
- Character appearances (hair, clothing, features)
- Color palette (hex codes for primary, secondary, accent, shadows, highlights)
- Lighting setup (key, fill, mood, practicals)
- Environment/location descriptions
- Key objects/props
- Overall style reference (directors, films)

This document is injected into every scene's visual prompt.
"""

from __future__ import annotations

import json

from video_pipeline.channels import get_channel_profile
from video_pipeline.log import get_logger
from video_pipeline.models import (
    CharacterProfile, ColorPalette, EnvironmentProfile, LightingSetup,
    ObjectProfile, PipelineRun, StageStatus, VisualBible,
)
from video_pipeline.providers.base import LLMProvider

log = get_logger(__name__)


async def generate_visual_bible(run: PipelineRun, llm: LLMProvider, feedback: str = "") -> VisualBible:
    """Analyze the script and generate a locked visual reference document."""
    stage = run.get_stage("visual_bible")
    stage.status = StageStatus.RUNNING
    stage.attempts += 1

    if not run.script:
        raise ValueError("No script available for visual bible generation")

    profile = get_channel_profile(run.channel)

    # Serialize all scenes for analysis
    scenes_text = "\n\n".join(
        f"SCENE {s.scene_number} ({s.duration_seconds}s):\n"
        f"  Narration: {s.narration}\n"
        f"  Visual: {s.visual_description}\n"
        f"  Text overlay: {s.text_overlay}"
        for s in run.script.scenes
    )

    prompt = f"""Analyze this script and create a VISUAL BIBLE — a locked reference document
that ensures every scene looks like it belongs in the same video.

CHANNEL: {profile.display_name}
CHANNEL STYLE: {profile.visual_style}
TONE: {profile.tone}
TITLE: {run.script.title}

FULL SCRIPT:
{scenes_text}

Create a comprehensive visual bible. Be EXTREMELY SPECIFIC — describe appearances in
enough detail that an AI image generator will produce consistent results across scenes.

For characters: specify exact hair color/style, skin tone, age range, build, clothing
items with colors, and any distinguishing features.

For colors: provide EXACT hex codes that create a cohesive mood.

For lighting: specify direction, intensity, quality, and any practical sources.

Return JSON:
{{
    "overall_style": "<e.g. 'documentary realism with dramatic lighting' or 'Fincher-esque dark procedural'>",
    "reference_directors": ["<director whose visual style to emulate>"],
    "color_palette": {{
        "primary": "<hex code — dominant mood color>",
        "secondary": "<hex code — supporting color>",
        "accent": "<hex code — highlight/pop>",
        "shadows": "<hex code — shadow tone>",
        "highlights": "<hex code — highlight tone>",
        "description": "<describe the palette mood in 5 words>"
    }},
    "lighting": {{
        "key_light": "<direction, quality, intensity>",
        "fill_light": "<direction, ratio to key>",
        "mood": "<overall lighting mood>",
        "time_of_day": "<when this takes place>",
        "practical_sources": "<any in-scene light sources>"
    }},
    "characters": [
        {{
            "name": "<character name or role>",
            "appearance": "<detailed: ethnicity, age, hair color/style, build, face shape>",
            "clothing": "<specific items, colors, textures, condition>",
            "distinguishing_features": "<scars, glasses, tattoos, accessories>",
            "color_associations": ["<hex codes linked to this character>"]
        }}
    ],
    "objects": [
        {{
            "name": "<prop/item name>",
            "description": "<material, color, size, condition, distinguishing marks>",
            "first_scene": <scene number where it first appears>
        }}
    ],
    "environments": [
        {{
            "name": "<location name>",
            "description": "<architecture, weather, era, materials, spatial layout>",
            "color_temperature": "<warm/cool/neutral>",
            "texture_notes": "<surface textures, wear, grime level>"
        }}
    ],
    "texture_keywords": ["<e.g. film grain, lens flare, motion blur, rain>"],
    "negative_prompt": "<things to AVOID: e.g. cartoon, anime, oversaturated, flat lighting>"
}}"""

    if feedback:
        prompt += f"\n\nPREVIOUS REVIEW FEEDBACK (address these issues):\n{feedback}"

    data, cost = await llm.generate_json(
        prompt,
        system="You are a cinematographer and production designer creating a visual reference bible for a short film.",
    )
    run.add_cost(cost)

    # Parse into structured model
    palette_data = data.get("color_palette", {})
    lighting_data = data.get("lighting", {})

    bible = VisualBible(
        overall_style=data.get("overall_style", profile.visual_style),
        reference_directors=data.get("reference_directors", []),
        color_palette=ColorPalette(
            primary=palette_data.get("primary", "#1a1a2e"),
            secondary=palette_data.get("secondary", "#16213e"),
            accent=palette_data.get("accent", "#e94560"),
            shadows=palette_data.get("shadows", "#0f0f1a"),
            highlights=palette_data.get("highlights", "#f5f5dc"),
            description=palette_data.get("description", ""),
        ),
        lighting=LightingSetup(
            key_light=lighting_data.get("key_light", ""),
            fill_light=lighting_data.get("fill_light", ""),
            mood=lighting_data.get("mood", ""),
            time_of_day=lighting_data.get("time_of_day", ""),
            practical_sources=lighting_data.get("practical_sources", ""),
        ),
        characters=[CharacterProfile.model_validate(c) for c in data.get("characters", [])],
        objects=[ObjectProfile.model_validate(o) for o in data.get("objects", [])],
        environments=[EnvironmentProfile.model_validate(e) for e in data.get("environments", [])],
        texture_keywords=data.get("texture_keywords", []),
        negative_prompt=data.get("negative_prompt", ""),
    )

    run.visual_bible = bible
    stage.status = StageStatus.PASSED
    log.info(
        f"[visual_bible] Generated — {len(bible.characters)} characters, "
        f"{len(bible.environments)} environments, palette: {bible.color_palette.description}"
    )
    return bible


def build_consistency_prompt(bible: VisualBible, scene_number: int, script_scene=None) -> str:
    """Build a visual consistency injection string for a scene's generation prompt.

    This is injected into every visual/video generation prompt to maintain
    cross-scene coherence.
    """
    parts = []

    # Style reference
    parts.append(f"VISUAL STYLE: {bible.overall_style}")
    if bible.reference_directors:
        parts.append(f"REFERENCE: visual tone of {', '.join(bible.reference_directors)}")

    # Color palette
    p = bible.color_palette
    parts.append(
        f"COLOR PALETTE: Primary {p.primary}, Secondary {p.secondary}, "
        f"Accent {p.accent}, Shadows {p.shadows}, Highlights {p.highlights}. "
        f"Mood: {p.description}."
    )

    # Lighting
    lt = bible.lighting
    parts.append(
        f"LIGHTING: {lt.mood}. Key light: {lt.key_light}. Fill: {lt.fill_light}. "
        f"Time: {lt.time_of_day}."
    )
    if lt.practical_sources:
        parts.append(f"Practical lights: {lt.practical_sources}.")

    # Characters present in this scene
    if script_scene and script_scene.characters_present:
        for char_name in script_scene.characters_present:
            char = next((c for c in bible.characters if c.name == char_name), None)
            if char:
                parts.append(
                    f"CHARACTER '{char.name}': {char.appearance}. "
                    f"Wearing: {char.clothing}. {char.distinguishing_features}"
                )
    elif bible.characters:
        # If no specific character tracking, include all characters
        for char in bible.characters:
            parts.append(
                f"CHARACTER '{char.name}': {char.appearance}. "
                f"Wearing: {char.clothing}. {char.distinguishing_features}"
            )

    # Objects present
    if script_scene and script_scene.objects_present:
        for obj_name in script_scene.objects_present:
            obj = next((o for o in bible.objects if o.name == obj_name), None)
            if obj:
                parts.append(f"PROP '{obj.name}': {obj.description}")
    else:
        relevant_objects = [o for o in bible.objects if o.first_scene <= scene_number]
        for obj in relevant_objects:
            parts.append(f"PROP '{obj.name}': {obj.description}")

    # Environment
    if bible.environments:
        env = bible.environments[0]  # Primary environment
        parts.append(f"SETTING: {env.name} — {env.description}. Textures: {env.texture_notes}")

    # Texture
    if bible.texture_keywords:
        parts.append(f"TEXTURE/POST: {', '.join(bible.texture_keywords)}")

    # Negative prompt
    if bible.negative_prompt:
        parts.append(f"AVOID: {bible.negative_prompt}")

    return "\n".join(parts)
