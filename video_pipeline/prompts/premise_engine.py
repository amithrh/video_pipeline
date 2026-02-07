"""Unknown Facts Premise Engine — proven viral formulas grounded in real channel research.

Based on analysis of: Ridddle, Bright Side, Be Amazed, FactVerse, Factnomenal, The Infographics Show.
Encodes their narrative structures, hook patterns, pacing rules, and realism techniques.
"""

from __future__ import annotations

import random
from video_pipeline.models import Channel


# ── Proven Premise Structures ─────────────────────────────────────────

PREMISE_STRUCTURES = {
    "impossible_scale": {
        "name": "The Impossible Scale",
        "description": "Start relatable, escalate through increasingly mind-blowing examples",
        "template": "A [common thing] is [size]. But [rare thing] is [bigger]. And [extreme thing] is [mind-blowing]...",
        "scene_count": (4, 6),
        "seconds_per_scene": (5, 8),
        "example": "An ant lifts 50x its weight. A dung beetle lifts 1,141x. A leaf-cutter colony moves 50 tons/year.",
        "narration_pattern": "escalation — each fact tops the last, climax at ~70% mark",
    },
    "what_would_happen": {
        "name": "What Would Happen If...",
        "description": "Pose impossible scenario, walk through consequences step by step",
        "template": "What would happen if [impossible event]? In the first [time], [consequence]...",
        "scene_count": (4, 6),
        "seconds_per_scene": (6, 10),
        "example": "What if the Moon disappeared? First hour: tides collapse. First week: axial wobble.",
        "narration_pattern": "timeline — consequences unfold chronologically",
    },
    "things_youre_doing_wrong": {
        "name": "Things You're Doing Wrong",
        "description": "Show common behavior, reveal 'correct' way, explain why",
        "template": "You've been [action] wrong your entire life. Here's why...",
        "scene_count": (3, 4),
        "seconds_per_scene": (10, 15),
        "example": "You peel bananas from the stem. Monkeys do it from the bottom because...",
        "narration_pattern": "correction — wrong way → right way → science behind it",
    },
    "hidden_truth": {
        "name": "The Hidden Truth",
        "description": "Present familiar thing, reveal hidden layer, explain implications",
        "template": "There's a reason [familiar thing] is [hidden detail] and nobody notices...",
        "scene_count": (3, 5),
        "seconds_per_scene": (6, 10),
        "example": "Airplane windows have tiny holes. It's not what you think...",
        "narration_pattern": "mystery box — setup → false answer → real answer → payoff",
    },
    "countdown": {
        "name": "Countdown",
        "description": "Numbered list from least to most impressive",
        "template": "5 [things] that [shocking claim]. Number 1 will [reaction]...",
        "scene_count": (5, 7),
        "seconds_per_scene": (5, 8),
        "example": "5 places where gravity doesn't work. #1 defies all physics...",
        "narration_pattern": "ranked list — #5 to #1, each more impressive, #1 gets 2x time",
    },
    "this_exists": {
        "name": "This Exists And You Had No Idea",
        "description": "Reveal something real but unknown to most people",
        "template": "There's a [thing] in [place] that nobody can explain...",
        "scene_count": (3, 5),
        "seconds_per_scene": (8, 12),
        "example": "There's a lake in the Sahara desert that nobody can explain...",
        "narration_pattern": "discovery — reveal → context → mystery deepens",
    },
    "micro_story": {
        "name": "Micro-Story Cold Open",
        "description": "Historical/real event told as dramatic micro-narrative",
        "template": "In [year], [person] [extraordinary action]. What happened next changed everything.",
        "scene_count": (4, 5),
        "seconds_per_scene": (8, 12),
        "example": "In 1971, a man jumped from a plane with $200K. He was never found.",
        "narration_pattern": "narrative arc — setup → action → twist → aftermath",
    },
}


# ── Hook Formulas (first 1.5-2.0 seconds) ────────────────────────────

HOOK_FORMULAS = [
    {
        "name": "Bold False Assumption",
        "pattern": "You think [belief]? You're wrong.",
        "visual": "Immediate close-up of subject, slight zoom in. Key claim in text overlay.",
        "duration_seconds": 1.5,
    },
    {
        "name": "Impossible Statistic",
        "pattern": "[Shocking number] + [unexpected context]",
        "visual": "Number animated counting up, scale comparison graphic.",
        "duration_seconds": 2.0,
    },
    {
        "name": "Forbidden Knowledge",
        "pattern": "They don't want you to know [this]...",
        "visual": "Dark/moody, close-up of 'forbidden' subject, heavy vignette.",
        "duration_seconds": 1.5,
    },
    {
        "name": "Instant Jeopardy",
        "pattern": "[Subject] can kill you in [short time].",
        "visual": "Dramatic reveal of dangerous subject. Red-tinted. Extreme close-up.",
        "duration_seconds": 1.5,
    },
    {
        "name": "Point of No Return",
        "pattern": "If [this happens], there's nothing you can do.",
        "visual": "POV or close-up of warning sign. Urgent push-in.",
        "duration_seconds": 2.0,
    },
    {
        "name": "The Question You Never Asked",
        "pattern": "Have you ever wondered why [mundane thing] is [detail]?",
        "visual": "Mundane object in frame, desaturated with question mark treatment.",
        "duration_seconds": 2.0,
    },
    {
        "name": "Direct Challenge",
        "pattern": "I bet you can't [simple task]. Here's why.",
        "visual": "Direct-to-camera or POV attempting the action.",
        "duration_seconds": 2.0,
    },
    {
        "name": "Reveal Tease",
        "pattern": "This is the [superlative] [thing] in the world. Nobody knows it exists.",
        "visual": "Wide establishing shot zooming in. Dramatic lighting.",
        "duration_seconds": 2.0,
    },
    {
        "name": "Time Bomb",
        "pattern": "By [year], [shocking prediction].",
        "visual": "Date/year text overlay with dramatic background. Clock element.",
        "duration_seconds": 1.5,
    },
    {
        "name": "What If",
        "pattern": "What would happen if [impossible scenario]?",
        "visual": "AI-rendered scenario beginning to unfold. Cinematic, surreal.",
        "duration_seconds": 2.0,
    },
    {
        "name": "Sensory Trigger",
        "pattern": "[2s stunning visual] then first narration line.",
        "visual": "Most visually stunning shot goes first. Pure visual arrest. No text.",
        "duration_seconds": 2.0,
    },
    {
        "name": "Micro-Story",
        "pattern": "In [year], [person] [did something]. What happened next changed everything.",
        "visual": "Historical/documentary style. Archival or cinematic recreation.",
        "duration_seconds": 2.5,
    },
]


# ── Realism Techniques ────────────────────────────────────────────────

REALISM_TECHNIQUES = {
    "documentary_framing": {
        "description": "Handheld micro-shake, rack focus simulation, rule-of-thirds placement",
        "prompt_injection": (
            "Documentary-style composition. Slight handheld camera feel with subtle micro-shake. "
            "Subject placed at rule-of-thirds intersection, not dead center. "
            "Shallow depth of field with rack focus. Shot on Canon EOS R5, natural lighting."
        ),
    },
    "ken_burns": {
        "description": "Slow pan/zoom on still images to create movement",
        "prompt_injection": (
            "Ken Burns documentary style. Slow zoom from 100% to 110% over the shot duration. "
            "Slight diagonal drift. Drawing closer to the subject of interest."
        ),
    },
    "archival_aesthetic": {
        "description": "Make AI-generated content look like real historical footage",
        "prompt_injection": (
            "Photorealistic documentary photograph style. Film grain texture, slight color shift. "
            "Natural imperfections — dust particles, lens softness at edges. "
            "Archival quality, as if captured by a real camera on location."
        ),
    },
    "data_overlay": {
        "description": "Scientific data visualizations overlaid on footage",
        "prompt_injection": (
            "Scientific visualization overlay. Thin measurement lines, scale bars, "
            "coordinate readouts in monospace font. Clean infographic style."
        ),
    },
    "impossible_witness": {
        "description": "AI-generated 'witness' shots of events that can't be filmed",
        "prompt_injection": (
            "Photorealistic photograph as if a camera were present at this moment. "
            "Shot on professional camera, 35mm lens, natural lighting. "
            "Documentary realism, not stylized or artistic."
        ),
    },
    "scale_comparison": {
        "description": "Place unfamiliar things next to familiar objects for scale",
        "prompt_injection": (
            "Scale comparison composite. Familiar reference object (person, car, building) "
            "shown alongside the subject for size reference. Clear sense of scale."
        ),
    },
    "scientific_visualization": {
        "description": "Clean 3D diagram style with cinematic lighting",
        "prompt_injection": (
            "Scientific 3D visualization with cinematic lighting. Clean diagram style, "
            "cross-section view, labeled components. Dark background, volumetric light. "
            "Like a high-budget science documentary render."
        ),
    },
}


# ── Color Grade Profiles ──────────────────────────────────────────────

FACT_COLOR_PROFILES = {
    "dark_dramatic": {
        "name": "Dark Dramatic (Ridddle/FactVerse)",
        "shadows": "#0D1B2A",
        "midtones_tint": "desaturated teal",
        "highlights": "#FFB74D",
        "contrast": "+30%",
        "vignette": "40-60% corner darkening",
        "prompt_tag": "dark cinematic color grade, teal shadows, amber highlights, high contrast, heavy vignette",
    },
    "bright_educational": {
        "name": "Bright Educational (Bright Side)",
        "shadows": "#1A1A1A",
        "midtones_tint": "warm, high saturation",
        "highlights": "#FFFFFF",
        "contrast": "+10-15%",
        "vignette": "none",
        "prompt_tag": "bright educational style, clean colors, high saturation, minimal shadows, friendly tone",
    },
    "nature_documentary": {
        "name": "Nature Documentary (Factnomenal)",
        "shadows": "#0A1F0A",
        "midtones_tint": "natural greens",
        "highlights": "cool blue",
        "contrast": "+20%",
        "vignette": "subtle 15-20%",
        "prompt_tag": "nature documentary color grade, deep greens, cool highlights, slight film grain",
    },
}


# ── Pacing Rules ──────────────────────────────────────────────────────

PACING_RULES = {
    "fast": {
        "facts_per_minute": (5, 7),
        "seconds_per_clip": (3, 5),
        "max_single_shot": 7,
        "min_single_shot": 2,
        "narration_wpm": (150, 170),
        "first_reveal_by": 8,        # seconds
        "climax_at_percent": (65, 75),
        "retention_hook_at_percent": (40, 50),
        "pause_before_reveal": 0.4,   # seconds
    },
    "medium": {
        "facts_per_minute": (3, 5),
        "seconds_per_clip": (4, 7),
        "max_single_shot": 10,
        "min_single_shot": 3,
        "narration_wpm": (130, 150),
        "first_reveal_by": 10,
        "climax_at_percent": (60, 70),
        "retention_hook_at_percent": (45, 55),
        "pause_before_reveal": 0.5,
    },
}


# ── Transition Catalog ────────────────────────────────────────────────

TRANSITIONS = {
    "fact_to_fact": {
        "type": "hard_cut",
        "duration": 0.0,
        "note": "Contrast shot scales: wide→close-up. Audio whoosh 0.3s.",
    },
    "topic_to_topic": {
        "type": "zoom_cut",
        "duration": 0.5,
        "note": "Zoom cut or whip pan + brief text card ('But that's not all...')",
    },
    "setup_to_reveal": {
        "type": "cut_with_pause",
        "duration": 0.5,
        "note": "0.5s narration pause + zoom cut. Optional 2-3 frame black.",
    },
    "question_to_answer": {
        "type": "hard_cut_bass",
        "duration": 0.0,
        "note": "Hard cut with bass drop SFX. Different scale/angle than question shot.",
    },
}


# ── Text Overlay Styles ──────────────────────────────────────────────

TEXT_OVERLAY_STYLES = {
    "punch_word": {
        "description": "1-3 words at a time, centered, bold condensed sans-serif",
        "font_style": "Bold condensed (Bebas Neue/Oswald/Anton)",
        "size": "15-20% of frame height for key words",
        "color": "#FFFFFF with slight drop shadow",
        "highlight_color": "#FFD600 on most shocking word",
        "animation": "scale 90%→100% over 0.15s, hold 1s, fade 0.1s",
    },
    "subtitle_track": {
        "description": "Full sentence in bottom third with current-word highlight",
        "font_style": "Semi-bold sans-serif (Inter/SF Pro)",
        "size": "5-7% of frame height",
        "color": "White on semi-transparent black bar",
        "highlight_color": "Accent color on current spoken word",
        "animation": "fade in/out with narration timing",
    },
    "data_label": {
        "description": "Technical callout with line pointing to subject",
        "font_style": "Monospace (Roboto Mono)",
        "size": "3-5% of frame height",
        "color": "#76FF03 or #00E5FF on dark backgrounds",
        "highlight_color": "same",
        "animation": "draw-on letter by letter, 30ms per char",
    },
}


# ── Public API ────────────────────────────────────────────────────────

def get_premise_structures() -> dict:
    return PREMISE_STRUCTURES


def get_random_hook() -> dict:
    return random.choice(HOOK_FORMULAS)


def get_realism_technique(name: str) -> dict:
    return REALISM_TECHNIQUES.get(name, REALISM_TECHNIQUES["documentary_framing"])


def get_all_realism_prompts() -> str:
    """Combine all realism techniques into a single prompt injection string."""
    return " ".join(t["prompt_injection"] for t in REALISM_TECHNIQUES.values())


def get_pacing_rules(pacing: str) -> dict:
    return PACING_RULES.get(pacing, PACING_RULES["fast"])


def build_premise_context(structure_name: str | None = None) -> str:
    """Build a premise context string for the script generator."""
    if structure_name and structure_name in PREMISE_STRUCTURES:
        s = PREMISE_STRUCTURES[structure_name]
    else:
        s = random.choice(list(PREMISE_STRUCTURES.values()))

    hooks = random.sample(HOOK_FORMULAS, min(3, len(HOOK_FORMULAS)))

    return f"""PROVEN PREMISE STRUCTURE: {s['name']}
Description: {s['description']}
Template: {s['template']}
Example: {s['example']}
Narration pattern: {s['narration_pattern']}
Target scene count: {s['scene_count'][0]}-{s['scene_count'][1]}
Target seconds/scene: {s['seconds_per_scene'][0]}-{s['seconds_per_scene'][1]}

PROVEN HOOK FORMULAS (use one):
{chr(10).join(f"- {h['name']}: {h['pattern']} (visual: {h['visual']})" for h in hooks)}

REALISM REQUIREMENTS:
- Every visual description must be photorealistic, as if shot by a real camera
- Use documentary-style composition (rule of thirds, shallow DoF)
- Include specific camera details: lens (35mm/50mm/85mm), lighting type
- For 'impossible' scenes, describe as photorealistic witness shots
- Add subtle film grain, natural imperfections for authenticity"""
