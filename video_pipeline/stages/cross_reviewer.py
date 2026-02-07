"""Cross-review stage — Gemini reviews each stage's output.

Supports both text-only and multimodal review:
- Script, Visual Bible, Cinematography: text review (JSON content)
- Audio: multimodal (sends actual audio files for Gemini to listen)
- Visuals: multimodal (sends generated images/video for Gemini to see)
- Assembly: multimodal (sends final assembled video for full review)
"""

from __future__ import annotations

from video_pipeline.log import get_logger
from video_pipeline.models import PipelineRun, ReviewResult
from video_pipeline.providers.base import LLMProvider

log = get_logger(__name__)


async def cross_review(
    run: PipelineRun,
    reviewer: LLMProvider,
    stage_name: str,
    content: str,
    rubric: str,
    threshold: float = 7.0,
    files: list[str] | None = None,
) -> ReviewResult:
    """Have a reviewer LLM score content against a rubric.

    Args:
        files: Optional list of media file paths for multimodal review
               (audio .mp3, video .mp4, images .png).
               Gemini will listen/watch these alongside the text rubric.

    Returns ReviewResult with score and pass/fail based on threshold.
    """
    prompt = f"""You are a quality reviewer for short-form video content.

CHANNEL: {run.channel.value}
THEME: {run.theme}
STAGE: {stage_name}

RUBRIC:
{rubric}

CONTENT TO REVIEW:
{content}

Score each rubric criterion 1-10, then give an overall score 1-10.
Be strict — only score 8+ if genuinely excellent.
Return JSON:
{{
    "score": <overall float>,
    "feedback": "<2-3 sentences of specific feedback>",
    "suggestions": ["<actionable improvement 1>", "<actionable improvement 2>"],
    "rubric_scores": {{"<criterion>": <score>, ...}}
}}"""

    if files:
        # Multimodal review — send files to Gemini
        file_context = "\n".join(f"- {f}" for f in files)
        prompt += f"\n\nATTACHED FILES (review these alongside the text content):\n{file_context}"
        data, cost = await reviewer.generate_json_multimodal(
            prompt,
            files=files,
            system="You are a strict but fair content reviewer with expertise in video production.",
        )
    else:
        data, cost = await reviewer.generate_json(
            prompt,
            system="You are a strict but fair content reviewer.",
        )

    run.add_cost(cost)

    passed = data.get("score", 0) >= threshold
    result = ReviewResult(
        reviewer=reviewer.name,
        stage=stage_name,
        score=data.get("score", 0),
        passed=passed,
        feedback=data.get("feedback", ""),
        suggestions=data.get("suggestions", []),
        rubric_scores=data.get("rubric_scores", {}),
    )

    log.info(
        f"[{stage_name}] Review: {result.score:.1f}/10 "
        f"({'PASS' if result.passed else 'FAIL'}) by {reviewer.name}"
        f"{' (multimodal)' if files else ''}"
    )
    return result
