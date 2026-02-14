"""Cinematography Direction Layer — generates shot-by-shot camera plans.

Assigns camera angles, movements, focal lengths, depth of field, and transitions
for each scene based on channel type, narrative beat, and visual storytelling principles.

Channel-specific shot vocabularies:
- Unknown Facts: documentary-style with dramatic reveals
- AI News: clean screen recordings with presenter shots
- Series: cinematic thriller framing with tension-building camera work
"""

from __future__ import annotations

import json

from video_pipeline.channels import get_channel_profile
from video_pipeline.log import get_logger
from video_pipeline.models import (
    Channel, CinematographyPlan, PipelineRun, ShotDirection, StageStatus,
)
from video_pipeline.providers.base import LLMProvider

log = get_logger(__name__)

# ── Channel-specific shot vocabularies ─────────────────────────────────

SHOT_VOCABULARY = {
    Channel.UNKNOWN_FACTS: {
        "preferred_shots": [
            "establishing wide shot — sweeping landscape or location",
            "slow push-in close-up — dramatic detail reveal",
            "overhead birds-eye — maps, diagrams, scale",
            "POV shot — viewer as explorer/discoverer",
            "rack focus — shift from foreground clue to background reveal",
            "Ken Burns pan across archival/still image",
            "data visualization overlay — numbers, charts animated in",
        ],
        "preferred_movements": [
            "slow_push_in",  # builds mystery
            "static",  # documentary authority
            "slow_pan",  # revealing landscape
            "ken_burns",  # archival images
        ],
        "editing_rhythm": "Quick cuts every 3-4 seconds, accelerating toward reveals. Pause on reveals for 1.5s.",
        "transition_style": "Hard cuts for facts, dissolves for atmosphere, fade-to-black for segment breaks.",
        "lens_preference": "35mm for wides, 85mm for details, 50mm for mid-range authority shots",
    },
    Channel.AI_NEWS: {
        "preferred_shots": [
            "medium shot — presenter/authority framing",
            "screen recording close-up — UI demonstration",
            "over-shoulder — looking at screen/device",
            "split-screen comparison — before/after, old/new",
            "product close-up — device or interface detail",
            "text-heavy infographic — key stats, features",
        ],
        "preferred_movements": [
            "static",
            "gentle_float",  # subtle movement to keep energy
            "zoom_to_detail",
        ],
        "editing_rhythm": "Medium pace, 4-5 second shots. Hold on UI demos for 3-4s. Quick cuts for lists.",
        "transition_style": "Clean cuts, slide transitions for comparisons, zoom transitions for details.",
        "lens_preference": "50mm for presenter shots, macro for UI details",
    },
    Channel.SERIES: {
        "preferred_shots": [
            "extreme close-up — eyes, hands, small objects for tension",
            "wide establishing — moody location with character small in frame",
            "low angle — power/threat, character looming",
            "dutch angle — disorientation, psychological tension",
            "over-shoulder two-shot — confrontation, dialogue",
            "POV handheld — chase, investigation, panic",
            "mirror/reflection shot — duality, hidden truth",
            "silhouette shot — mystery, identity concealment",
            "slow dolly forward — approaching danger/revelation",
        ],
        "preferred_movements": [
            "slow_push_in",  # tension building
            "static",  # held tension
            "handheld",  # urgency, chaos
            "slow_dolly",  # approaching revelation
            "pull_back_reveal",  # scope reveal
        ],
        "editing_rhythm": "Long takes (5-8s) for tension building, rapid cuts (1-2s) for action/crisis. Final shot held 3s.",
        "transition_style": "Hard cuts for tension, match cuts for thematic links, fade-to-black for cliffhangers, smash cuts for shock.",
        "lens_preference": "85mm for close-ups (compression, intimacy), 24mm for wide establishing (distortion, unease), 50mm for neutral",
    },
}


# ── Beat-based shot assignment rules ──────────────────────────────────

NARRATIVE_BEAT_SHOTS = {
    "hook": {
        "shot_type": "extreme_close_up",
        "camera_movement": "static",
        "camera_angle": "eye_level",
        "depth_of_field": "shallow",
        "transition_in": "fade_from_black",
    },
    "reveal": {
        "shot_type": "wide",
        "camera_movement": "pull_back_reveal",
        "camera_angle": "eye_level",
        "depth_of_field": "deep",
        "transition_in": "cut",
    },
    "tension": {
        "shot_type": "close_up",
        "camera_movement": "slow_push_in",
        "camera_angle": "eye_level",
        "depth_of_field": "shallow",
        "transition_in": "cut",
    },
    "action": {
        "shot_type": "medium",
        "camera_movement": "handheld",
        "camera_angle": "low_angle",
        "depth_of_field": "deep",
        "transition_in": "cut",
    },
    "resolution": {
        "shot_type": "wide",
        "camera_movement": "slow_pull_back",
        "camera_angle": "high_angle",
        "depth_of_field": "deep",
        "transition_in": "dissolve",
    },
    "cliffhanger": {
        "shot_type": "extreme_close_up",
        "camera_movement": "static",
        "camera_angle": "dutch_angle",
        "depth_of_field": "shallow",
        "transition_out": "fade_to_black",
    },
    "information": {
        "shot_type": "medium",
        "camera_movement": "static",
        "camera_angle": "eye_level",
        "depth_of_field": "deep",
        "transition_in": "cut",
    },
}


async def generate_cinematography(run: PipelineRun, llm: LLMProvider, feedback: str = "") -> CinematographyPlan:
    """Generate a shot-by-shot cinematography plan for the script."""
    stage = run.get_stage("cinematography")
    stage.status = StageStatus.RUNNING
    stage.attempts += 1

    if not run.script:
        raise ValueError("No script available for cinematography planning")

    profile = get_channel_profile(run.channel)
    vocab = SHOT_VOCABULARY.get(run.channel, SHOT_VOCABULARY[Channel.UNKNOWN_FACTS])

    scenes_text = "\n".join(
        f"Scene {s.scene_number} ({s.duration_seconds}s): {s.narration[:80]}... | Visual: {s.visual_description[:80]}..."
        for s in run.script.scenes
    )

    prompt = f"""You are a cinematographer planning shot-by-shot camera direction for a short-form vertical video (9:16).

CHANNEL: {profile.display_name}
TONE: {profile.tone}
PACING: {profile.pacing}

PREFERRED SHOT TYPES for this channel:
{chr(10).join('- ' + s for s in vocab['preferred_shots'])}

PREFERRED CAMERA MOVEMENTS: {', '.join(vocab['preferred_movements'])}
EDITING RHYTHM: {vocab['editing_rhythm']}
TRANSITION STYLE: {vocab['transition_style']}
LENS PREFERENCES: {vocab['lens_preference']}

SCENES:
{scenes_text}

For each scene, assign specific cinematography. Consider:
1. Scene 1 is always the HOOK — it must grab attention instantly
2. Vary shot types — don't repeat the same framing consecutively
3. Match camera movement to emotional beat (static for tension, handheld for chaos)
4. Use shallow DoF for intimate/dramatic moments, deep for establishing/information
5. Last scene should have a strong transition out (fade for cliffhanger, cut for CTA)
6. Every camera choice should serve the storytelling, not just look cool

Return JSON:
{{
    "shots": [
        {{
            "scene_number": <int>,
            "shot_type": "<extreme_close_up|close_up|medium|wide|establishing|pov|overhead|dutch>",
            "camera_movement": "<static|slow_push_in|pull_back|pan_left|pan_right|tracking|handheld|dolly|ken_burns>",
            "camera_angle": "<eye_level|low_angle|high_angle|dutch_angle|birds_eye|worms_eye>",
            "focal_length": "<lens mm equivalent, e.g. 24mm, 50mm, 85mm, 135mm>",
            "depth_of_field": "<shallow|deep|rack_focus>",
            "composition": "<rule of thirds|centered|leading lines|framed|negative space|symmetrical>",
            "transition_in": "<cut|dissolve|fade_from_black|whip_pan|match_cut|smash_cut>",
            "transition_out": "<cut|dissolve|fade_to_black|whip_pan|match_cut|smash_cut>"
        }}
    ],
    "overall_movement_style": "<describe the camera personality in one sentence>",
    "editing_rhythm": "<describe the cut timing pattern>"
}}"""

    if feedback:
        prompt += f"\n\nPREVIOUS REVIEW FEEDBACK (address these issues):\n{feedback}"

    data, cost = await llm.generate_json(
        prompt,
        system="You are a cinematographer with 20 years of experience in both documentary and narrative filmmaking.",
    )
    run.add_cost(cost)

    shots = [ShotDirection.model_validate(s) for s in data.get("shots", [])]

    plan = CinematographyPlan(
        shots=shots,
        overall_movement_style=data.get("overall_movement_style", ""),
        editing_rhythm=data.get("editing_rhythm", vocab["editing_rhythm"]),
    )

    # Attach shot directions to script scenes
    for shot in shots:
        scene = next(
            (s for s in run.script.scenes if s.scene_number == shot.scene_number), None
        )
        if scene:
            scene.shot_direction = shot

    run.cinematography = plan
    stage.status = StageStatus.PASSED
    log.info(f"[cinematography] Planned {len(shots)} shots, style: {plan.overall_movement_style[:60]}")
    return plan


def build_shot_prompt(shot: ShotDirection) -> str:
    """Convert a ShotDirection into natural language for the video generation prompt."""
    parts = []

    # Shot type mapping to natural language
    shot_descriptions = {
        "extreme_close_up": "Extreme close-up shot, tight framing on details",
        "close_up": "Close-up shot, face or object fills the frame",
        "medium": "Medium shot, waist-up framing",
        "wide": "Wide shot, full scene visible with environment",
        "establishing": "Establishing wide shot, location-setting",
        "pov": "POV first-person perspective shot",
        "overhead": "Overhead bird's-eye view looking down",
        "dutch": "Dutch angle, tilted frame for tension",
    }
    parts.append(shot_descriptions.get(shot.shot_type, f"{shot.shot_type} shot"))

    # Camera movement
    movement_descriptions = {
        "static": "camera locked off, perfectly still",
        "slow_push_in": "camera slowly pushing in, tightening the frame",
        "pull_back": "camera pulling back to reveal more",
        "pull_back_reveal": "camera pulling back for a dramatic reveal",
        "pan_left": "camera panning left across the scene",
        "pan_right": "camera panning right across the scene",
        "tracking": "camera tracking alongside the subject",
        "handheld": "handheld camera, subtle organic movement",
        "dolly": "smooth dolly movement forward",
        "slow_dolly": "slow deliberate dolly movement",
        "ken_burns": "slow pan across image, Ken Burns documentary style",
        "slow_pan": "slow panoramic pan across the scene",
        "slow_pull_back": "camera slowly pulling back",
        "gentle_float": "gentle floating camera movement",
        "zoom_to_detail": "zoom into detail",
    }
    if shot.camera_movement != "static":
        parts.append(movement_descriptions.get(shot.camera_movement, shot.camera_movement))

    # Angle
    if shot.camera_angle != "eye_level":
        angle_descriptions = {
            "low_angle": "shot from low angle looking up",
            "high_angle": "shot from high angle looking down",
            "dutch_angle": "tilted Dutch angle for unease",
            "birds_eye": "directly overhead bird's-eye view",
            "worms_eye": "extreme low angle from ground level",
        }
        parts.append(angle_descriptions.get(shot.camera_angle, shot.camera_angle))

    # Lens and DoF
    parts.append(f"{shot.focal_length} lens")
    if shot.depth_of_field == "shallow":
        parts.append("shallow depth of field, background blurred")
    elif shot.depth_of_field == "rack_focus":
        parts.append("rack focus shifting between foreground and background")

    # Composition
    if shot.composition:
        parts.append(f"composed with {shot.composition}")

    return ". ".join(parts) + "."
