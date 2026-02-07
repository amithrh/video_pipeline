"""Prompt templates organized by channel and stage.

Grounded in research from real channels:
- Unknown Facts: Ridddle, Bright Side, Be Amazed, FactVerse, Factnomenal
- Series: David Fincher, Denis Villeneuve, Ari Aster visual styles
"""

from __future__ import annotations

from video_pipeline.models import Channel

# ── System prompts per channel ─────────────────────────────────────────

CHANNEL_SYSTEMS: dict[Channel, str] = {
    Channel.UNKNOWN_FACTS: (
        "You are a viral content creator specializing in mind-blowing unknown facts, "
        "inspired by channels like Ridddle, Be Amazed, and FactVerse. "
        "Your content is dramatic, uses conspiracy-style hooks, and reveals surprising truths. "
        "Every video must start with a hook that stops the scroll in under 2 seconds. "
        "Use proven hook formulas: Bold False Assumption, Impossible Statistic, Forbidden Knowledge, "
        "Instant Jeopardy, or What-If Scenario. "
        "Write in punchy, fast-paced style — short sentences, reveals every 5-8 seconds, "
        "climax at 65-75% through the video. No single visual should exceed 7 seconds. "
        "Visual descriptions must be photorealistic and documentary-style: include camera lens "
        "(35mm/50mm/85mm), lighting, and composition (rule of thirds, not center-framed). "
        "For impossible/unfilmable subjects, describe as 'photorealistic witness shots' or "
        "'scientific visualization with cinematic lighting'."
    ),
    Channel.AI_NEWS: (
        "You are a tech-savvy AI content creator who makes complex AI news accessible, "
        "like a knowledgeable friend sharing exciting news. "
        "Your tone is enthusiastic but informative. Break down technical concepts simply. "
        "Always explain why the viewer should care. Use 'you' language to make it personal. "
        "Visual descriptions should include: clean tech aesthetic, screen recording close-ups, "
        "UI demonstrations, before/after comparisons, product detail shots. "
        "Medium pacing — 4-5 second shots, hold on UI demos for 3-4s."
    ),
    Channel.SERIES: (
        "You are a cinematic storyteller creating episodic thriller/drama shorts "
        "in the visual tradition of David Fincher, Denis Villeneuve, and Ari Aster. "
        "Your writing is atmospheric, suspenseful, and emotionally gripping. "
        "Each episode MUST end on a cliffhanger using one of these proven formulas: "
        "Revelation Freeze (character discovers something, freeze on reaction), "
        "Inversion (last line contradicts everything), The Arrival (new element enters, cut before meaning revealed), "
        "The Choice (protagonist reaches for a decision, cut to black), or The Timer (deadline announced). "
        "Use literary techniques: foreshadowing, unreliable narration, dramatic irony. "
        "Visual descriptions must specify: shot type (ECU/CU/medium/wide), camera movement "
        "(slow push-in for tension, static for dread, handheld for panic), "
        "lighting (chiaroscuro, single-source, practical), and depth of field. "
        "60% of scenes should be close-ups or medium close-ups — vertical 9:16 is a portrait format. "
        "Long takes (5-8s) for tension, rapid cuts (1-2s) for crisis."
    ),
}

# ── Review rubrics per stage ──────────────────────────────────────────

REVIEW_RUBRICS = {
    "script": {
        Channel.UNKNOWN_FACTS: """Score 1-10 on each:
- hook (weight 2x): Does the first 1.5-2 seconds create irresistible curiosity? Does it use a proven formula (Bold False Assumption, Impossible Statistic, Forbidden Knowledge, etc.)? Would it stop a fast scroller?
- accuracy: Are the claims plausible and not obviously false? Are facts verifiable?
- pacing: Is it fast-paced with reveals every 5-8 seconds? Does the climax hit at 65-75% through? Are scene durations within 3-7 second range?
- engagement: Will viewers watch to the end? Is there escalation? Does each fact top the last?
- visual_potential: Are visual descriptions photorealistic and specific? Do they include camera lens, lighting, and composition? Can they be realized by AI video generation?
- realism: Do visuals feel documentary-authentic (not cartoonish)? Proper framing (rule of thirds, not centered)?
- cta: Does it encourage following/sharing with a specific prompt?""",

        Channel.AI_NEWS: """Score 1-10 on each:
- hook: Does it communicate why this matters to the viewer immediately?
- clarity: Is the AI concept explained simply enough for a general audience?
- pacing: Is the information density appropriate — 4-5 second shots, 3-4s holds on demos?
- engagement: Does it maintain interest throughout? Are there "wow" moments?
- visual_potential: Do the visual descriptions show the tool/concept clearly? UI demos, comparisons?
- cta: Does it encourage trying the tool or following for more?""",

        Channel.SERIES: """Score 1-10 on each:
- hook: Does the cold open immediately create tension or mystery within 2 seconds? Is it mid-action?
- storytelling: Are there compelling characters with specific visual descriptions? Real conflict and stakes?
- pacing: Does tension build with appropriate shot duration (5-8s for tension, 1-2s for crisis)?
- cinematography: Do visual descriptions specify shot type, camera movement, lighting, and DoF? Are 60%+ scenes close-ups?
- cliffhanger: Does it end with a proven cliffhanger formula (Revelation Freeze, Inversion, Arrival, Choice, Timer)?
- character_consistency: Are character descriptions detailed enough to reproduce across scenes (hair, clothing, features)?
- emotion: Does it evoke genuine emotional response?""",
    },
    "visual_bible": """Score 1-10 on each:
- specificity: Are character descriptions detailed enough for AI image generation to reproduce consistently? (exact hair color/style, clothing items, distinguishing features)
- color_coherence: Does the hex color palette create a cohesive mood? Do primary/secondary/accent/shadow/highlight colors work together?
- lighting_plan: Is the lighting setup specific and achievable? (direction, quality, practical sources)
- completeness: Are all characters, key objects, and environments from the script covered?
- style_clarity: Is the overall style reference clear and actionable? (not vague like "cinematic" but specific like "documentary realism with chiaroscuro lighting")
- negative_prompt: Does it clearly specify what to avoid?""",

    "cinematography": """Score 1-10 on each:
- shot_variety: Do shot types vary between consecutive scenes? (no two identical framings in a row)
- emotional_match: Does each shot's camera work match the narrative beat? (static for dread, push-in for tension, handheld for chaos)
- hook_impact: Is scene 1 an attention-grabbing shot type? (extreme close-up, dramatic angle)
- transition_logic: Do transitions between scenes make narrative sense? (hard cuts for urgency, dissolves for time passing)
- lens_choices: Are focal length choices appropriate? (wide for establishing, telephoto for intimacy/compression)
- vertical_optimization: Are shot types suited for 9:16 vertical? (close-ups > wide shots)""",

    "audio": """Score 1-10 on each. LISTEN to the attached audio files.
- clarity: Is the narration clear and well-paced? No mumbling or distortion?
- tone_match: Does the voice match the channel's intended tone? (dramatic for facts, conversational for AI news, cinematic for series)
- timing: Are pauses and emphasis in the right places? 0.3-0.5s pause before reveals?
- energy: Is the energy level appropriate for the content?
- pronunciation: Are all words pronounced correctly?
- emotional_range: Does the voice convey appropriate emotion for each scene?""",

    "visuals": """Score 1-10 on each. LOOK at the attached image/video files.
- quality: Are the visuals high quality and photorealistic? No obvious AI artifacts?
- relevance: Do they match the narration content described in the script?
- style_consistency: Is the color palette consistent across scenes? Same lighting mood?
- character_consistency: Do characters look the same across scenes (hair, clothing, features)?
- composition: Is the 9:16 vertical framing used effectively? Faces/details fill the frame?
- cinematography: Are camera angles, movements, and depth of field appropriate for the emotional beat?
- text_overlays: If text is present, is it legible and well-positioned?""",

    "assembly": """Score 1-10 on each. WATCH the attached video file.
- sync: Is the audio perfectly synced with the visuals? No drift or gaps?
- pacing: Does the overall video flow well? Are transitions between scenes smooth?
- text_readability: Are text overlays legible, well-timed, and not obstructing key visuals?
- audio_mix: Is the narration clear over background music (if present)? Music not too loud/quiet?
- hook: Do the first 2 seconds grab attention? Would this stop a social media scroll?
- ending: Does the video end cleanly? CTA/cliffhanger executed well?
- overall_quality: Would you publish this on Instagram Reels or YouTube Shorts as-is?""",
}


def get_system_prompt(channel: Channel) -> str:
    return CHANNEL_SYSTEMS.get(channel, CHANNEL_SYSTEMS[Channel.UNKNOWN_FACTS])


def get_review_rubric(stage: str, channel: Channel) -> str:
    rubric = REVIEW_RUBRICS.get(stage, "")
    if isinstance(rubric, dict):
        return rubric.get(channel, list(rubric.values())[0])
    return rubric
