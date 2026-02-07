"""Stage 0: Theme Research — research what works for this theme/channel."""

from __future__ import annotations

from video_pipeline.channels import get_channel_profile
from video_pipeline.log import get_logger
from video_pipeline.models import PipelineRun, ThemeResearch, StageStatus
from video_pipeline.providers.base import LLMProvider

log = get_logger(__name__)


async def run_research(run: PipelineRun, llm: LLMProvider) -> ThemeResearch:
    """Research the theme to inform all downstream stages."""
    stage = run.get_stage("research")
    stage.status = StageStatus.RUNNING
    stage.attempts += 1

    profile = get_channel_profile(run.channel)

    prompt = f"""Research what makes short-form video content go viral for this theme and channel.

CHANNEL: {profile.display_name}
CHANNEL DESCRIPTION: {profile.description}
THEME/TOPIC: {run.theme}
TARGET TONE: {profile.tone}
TARGET DURATION: {profile.target_duration_seconds[0]}-{profile.target_duration_seconds[1]} seconds

Analyze:
1. What hooks work best for this type of content?
2. What visual styles are trending for this niche?
3. What audience segments engage most?
4. What are common mistakes to avoid?
5. What storytelling structures work for {profile.pacing}-paced content?

Return JSON:
{{
    "trends": ["<trend 1>", "<trend 2>", ...],
    "hooks": ["<hook idea 1>", "<hook idea 2>", ...],
    "audience_notes": "<who this content is for>",
    "style_notes": "<visual and editing style recommendations>",
    "insights": []
}}"""

    data, cost = await llm.generate_json(
        prompt,
        system=f"You are a viral content strategist specializing in {profile.display_name} content.",
    )
    run.add_cost(cost)

    research = ThemeResearch(
        theme=run.theme,
        channel=run.channel,
        trends=data.get("trends", []),
        hooks=data.get("hooks", []),
        audience_notes=data.get("audience_notes", ""),
        style_notes=data.get("style_notes", ""),
        raw_research=str(data),
    )

    run.research = research
    stage.status = StageStatus.PASSED
    log.info(f"[research] Completed — {len(research.trends)} trends, {len(research.hooks)} hooks")
    return research
