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
    criterion_floors: dict[str, float] | None = None,
) -> ReviewResult:
    """Have a reviewer LLM score content against a rubric.

    Args:
        files: Optional list of media file paths for multimodal review
               (audio .mp3, video .mp4, images .png).
               Gemini will listen/watch these alongside the text rubric.
        criterion_floors: Optional per-criterion minimum scores. If any
               criterion falls below its floor, the review fails even if
               the overall score passes the threshold.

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

    rubric_scores_raw = data.get("rubric_scores", {})
    rubric_scores = rubric_scores_raw if isinstance(rubric_scores_raw, dict) else {}
    passed = data.get("score", 0) >= threshold

    # Per-criterion hard gates — fail if any criterion below its floor
    failed_criteria: list[str] = []
    if passed and criterion_floors:
        for criterion, floor in criterion_floors.items():
            actual = rubric_scores.get(criterion, 0)
            if actual < floor:
                failed_criteria.append(f"{criterion}={actual:.0f}<{floor:.0f}")
        if failed_criteria:
            passed = False

    feedback = data.get("feedback", "")
    if failed_criteria:
        feedback += f" HARD GATE FAIL: {', '.join(failed_criteria)}"

    result = ReviewResult(
        reviewer=reviewer.name,
        stage=stage_name,
        score=data.get("score", 0),
        passed=passed,
        feedback=feedback,
        suggestions=data.get("suggestions", []),
        rubric_scores=rubric_scores,
    )

    gate_info = ""
    if failed_criteria:
        gate_info = f" [GATED: {', '.join(failed_criteria)}]"
    log.info(
        f"[{stage_name}] Review: {result.score:.1f}/10 "
        f"({'PASS' if result.passed else 'FAIL'}) by {reviewer.name}"
        f"{' (multimodal)' if files else ''}{gate_info}"
    )
    return result
