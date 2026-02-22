"""Tests for long-scene video segmentation planning."""

from video_pipeline.stages.visuals import _plan_video_segments


def test_short_duration_stays_single_clip():
    segments = _plan_video_segments(7.2, min_clip_seconds=5, max_clip_seconds=8)
    assert segments == [7]


def test_just_over_limit_uses_two_clips():
    segments = _plan_video_segments(9.0, min_clip_seconds=5, max_clip_seconds=8)
    assert len(segments) == 2
    assert all(5 <= s <= 8 for s in segments)
    assert sum(segments) >= 9


def test_one_minute_duration_stays_within_provider_bounds():
    segments = _plan_video_segments(60.0, min_clip_seconds=5, max_clip_seconds=8)
    assert all(5 <= s <= 8 for s in segments)
    assert sum(segments) >= 60
    assert sum(segments) <= 64
