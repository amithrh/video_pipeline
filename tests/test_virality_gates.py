"""Tests for per-criterion hard gates in cross-review."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from video_pipeline.models import Channel, PipelineRun, ReviewResult, CostEntry
from video_pipeline.stages.cross_reviewer import cross_review


@pytest.fixture
def mock_run():
    return PipelineRun(channel=Channel.UNKNOWN_FACTS, theme="test")


@pytest.fixture
def mock_reviewer():
    reviewer = MagicMock()
    reviewer.name = "test_reviewer"
    return reviewer


def _cost():
    return CostEntry(provider="test", operation="review", cost_usd=0.0)


@pytest.mark.asyncio
async def test_passes_when_all_criteria_above_floors(mock_run, mock_reviewer):
    """Overall 8.0 + all criteria above floors = PASS."""
    mock_reviewer.generate_json = AsyncMock(return_value=(
        {
            "score": 8.0,
            "feedback": "Good script.",
            "suggestions": [],
            "rubric_scores": {"hook": 9.0, "pacing": 8.0, "cta": 7.5, "engagement": 8.0},
        },
        _cost(),
    ))

    result = await cross_review(
        run=mock_run,
        reviewer=mock_reviewer,
        stage_name="script",
        content="test content",
        rubric="test rubric",
        threshold=7.5,
        criterion_floors={"hook": 8.0, "pacing": 7.0, "cta": 7.0, "engagement": 7.0},
    )
    assert result.passed is True


@pytest.mark.asyncio
async def test_fails_when_criterion_below_floor(mock_run, mock_reviewer):
    """Overall 8.0 but CTA=4.0 < floor 7.0 = FAIL via hard gate."""
    mock_reviewer.generate_json = AsyncMock(return_value=(
        {
            "score": 8.0,
            "feedback": "Good script but weak CTA.",
            "suggestions": ["Add a stronger CTA"],
            "rubric_scores": {"hook": 9.0, "pacing": 8.0, "cta": 4.0, "engagement": 8.0},
        },
        _cost(),
    ))

    result = await cross_review(
        run=mock_run,
        reviewer=mock_reviewer,
        stage_name="script",
        content="test content",
        rubric="test rubric",
        threshold=7.5,
        criterion_floors={"hook": 8.0, "pacing": 7.0, "cta": 7.0, "engagement": 7.0},
    )
    assert result.passed is False
    assert "HARD GATE FAIL" in result.feedback
    assert "cta=4" in result.feedback


@pytest.mark.asyncio
async def test_fails_when_multiple_criteria_below_floor(mock_run, mock_reviewer):
    """Multiple criteria below floors — all reported."""
    mock_reviewer.generate_json = AsyncMock(return_value=(
        {
            "score": 7.5,
            "feedback": "Mediocre.",
            "suggestions": [],
            "rubric_scores": {"hook": 6.0, "pacing": 5.0, "cta": 4.0, "engagement": 8.0},
        },
        _cost(),
    ))

    result = await cross_review(
        run=mock_run,
        reviewer=mock_reviewer,
        stage_name="script",
        content="test content",
        rubric="test rubric",
        threshold=7.5,
        criterion_floors={"hook": 8.0, "pacing": 7.0, "cta": 7.0, "engagement": 7.0},
    )
    assert result.passed is False
    assert "hook=" in result.feedback
    assert "pacing=" in result.feedback
    assert "cta=" in result.feedback


@pytest.mark.asyncio
async def test_no_floors_means_overall_only(mock_run, mock_reviewer):
    """Without criterion_floors, only overall threshold matters."""
    mock_reviewer.generate_json = AsyncMock(return_value=(
        {
            "score": 8.0,
            "feedback": "Fine.",
            "suggestions": [],
            "rubric_scores": {"hook": 9.0, "pacing": 2.0, "cta": 1.0},
        },
        _cost(),
    ))

    result = await cross_review(
        run=mock_run,
        reviewer=mock_reviewer,
        stage_name="script",
        content="test content",
        rubric="test rubric",
        threshold=7.5,
    )
    assert result.passed is True  # No floors → overall 8.0 >= 7.5 → pass


@pytest.mark.asyncio
async def test_overall_fail_overrides_good_criteria(mock_run, mock_reviewer):
    """Even if all criteria are great, overall below threshold = FAIL."""
    mock_reviewer.generate_json = AsyncMock(return_value=(
        {
            "score": 5.0,
            "feedback": "Poor overall.",
            "suggestions": [],
            "rubric_scores": {"hook": 9.0, "pacing": 9.0, "cta": 9.0, "engagement": 9.0},
        },
        _cost(),
    ))

    result = await cross_review(
        run=mock_run,
        reviewer=mock_reviewer,
        stage_name="script",
        content="test content",
        rubric="test rubric",
        threshold=7.5,
        criterion_floors={"hook": 8.0, "pacing": 7.0, "cta": 7.0},
    )
    assert result.passed is False  # overall 5.0 < 7.5


@pytest.mark.asyncio
async def test_missing_criterion_in_response_triggers_gate(mock_run, mock_reviewer):
    """If reviewer doesn't return a required criterion, default 0 triggers gate."""
    mock_reviewer.generate_json = AsyncMock(return_value=(
        {
            "score": 8.0,
            "feedback": "Fine.",
            "suggestions": [],
            "rubric_scores": {"hook": 9.0},  # missing pacing, cta
        },
        _cost(),
    ))

    result = await cross_review(
        run=mock_run,
        reviewer=mock_reviewer,
        stage_name="script",
        content="test content",
        rubric="test rubric",
        threshold=7.5,
        criterion_floors={"hook": 8.0, "pacing": 7.0, "cta": 7.0},
    )
    assert result.passed is False
    assert "pacing=" in result.feedback
    assert "cta=" in result.feedback


@pytest.mark.asyncio
async def test_empty_rubric_scores_still_triggers_gate(mock_run, mock_reviewer):
    """If rubric_scores is empty, all required criteria should fail to 0."""
    mock_reviewer.generate_json = AsyncMock(return_value=(
        {
            "score": 8.0,
            "feedback": "Overall sounds good.",
            "suggestions": [],
            "rubric_scores": {},
        },
        _cost(),
    ))

    result = await cross_review(
        run=mock_run,
        reviewer=mock_reviewer,
        stage_name="script",
        content="test content",
        rubric="test rubric",
        threshold=7.5,
        criterion_floors={"hook": 8.0, "pacing": 7.0, "cta": 7.0},
    )
    assert result.passed is False
    assert "hook=0<8" in result.feedback
    assert "pacing=0<7" in result.feedback
    assert "cta=0<7" in result.feedback


@pytest.mark.asyncio
async def test_non_dict_rubric_scores_triggers_gate(mock_run, mock_reviewer):
    """If rubric_scores has wrong type, parser should normalize to empty dict."""
    mock_reviewer.generate_json = AsyncMock(return_value=(
        {
            "score": 8.0,
            "feedback": "Overall sounds good.",
            "suggestions": [],
            "rubric_scores": ["hook", "pacing"],  # invalid shape
        },
        _cost(),
    ))

    result = await cross_review(
        run=mock_run,
        reviewer=mock_reviewer,
        stage_name="script",
        content="test content",
        rubric="test rubric",
        threshold=7.5,
        criterion_floors={"hook": 8.0},
    )
    assert result.passed is False
    assert "hook=0<8" in result.feedback
