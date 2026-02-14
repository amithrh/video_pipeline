"""Tests for script structural validation and null normalization."""

import pytest
from video_pipeline.channels import get_channel_profile
from video_pipeline.models import Channel, Script, ScriptScene, ReviewResult
from video_pipeline.stages.script import _validate_script_structure


def _make_scene(num: int, duration: float = 8.0, **overrides) -> ScriptScene:
    """Helper to create a valid ScriptScene."""
    defaults = {
        "scene_number": num,
        "duration_seconds": duration,
        "narration": f"Scene {num} narration text here.",
        "visual_description": f"Wide shot, dramatic lighting, scene {num}.",
        "text_overlay": "",
        "music_cue": "dramatic",
    }
    defaults.update(overrides)
    return ScriptScene(**defaults)


def _make_script(n_scenes: int = 4, duration_per: float = 10.0, **overrides) -> Script:
    """Helper to create a valid Script."""
    scenes = [_make_scene(i + 1, duration_per) for i in range(n_scenes)]
    defaults = {
        "title": "Test Script",
        "hook": "You won't believe this!",
        "scenes": scenes,
        "cta": "Follow for more!",
        "tone": "dramatic",
    }
    defaults.update(overrides)
    script = Script(**defaults)
    script.compute_duration()
    return script


class TestStructuralValidation:
    """Test _validate_script_structure catches bad scripts."""

    def test_valid_script_passes(self):
        profile = get_channel_profile(Channel.UNKNOWN_FACTS)
        script = _make_script(4, 10.0)
        errors = _validate_script_structure(script, profile)
        assert errors == []

    def test_too_few_scenes(self):
        profile = get_channel_profile(Channel.UNKNOWN_FACTS)
        script = _make_script(1, 30.0)
        errors = _validate_script_structure(script, profile)
        assert any("Too few scenes" in e for e in errors)

    def test_too_many_scenes(self):
        profile = get_channel_profile(Channel.UNKNOWN_FACTS)
        script = _make_script(8, 5.0)
        errors = _validate_script_structure(script, profile)
        assert any("Too many scenes" in e for e in errors)

    def test_duration_too_short(self):
        profile = get_channel_profile(Channel.UNKNOWN_FACTS)  # min 30s
        script = _make_script(3, 2.0)  # 6s total — way below 30s * 0.5 = 15s
        errors = _validate_script_structure(script, profile)
        assert any("far below" in e for e in errors)

    def test_duration_too_long(self):
        profile = get_channel_profile(Channel.UNKNOWN_FACTS)  # max 60s
        script = _make_script(5, 40.0)  # 200s total — way above 60s * 1.5 = 90s
        errors = _validate_script_structure(script, profile)
        assert any("far above" in e for e in errors)

    def test_missing_hook(self):
        profile = get_channel_profile(Channel.UNKNOWN_FACTS)
        script = _make_script(4, 10.0, hook="")
        errors = _validate_script_structure(script, profile)
        assert any("Missing hook" in e for e in errors)

    def test_whitespace_only_hook(self):
        profile = get_channel_profile(Channel.UNKNOWN_FACTS)
        script = _make_script(4, 10.0, hook="   ")
        errors = _validate_script_structure(script, profile)
        assert any("Missing hook" in e for e in errors)

    def test_missing_cta(self):
        profile = get_channel_profile(Channel.UNKNOWN_FACTS)
        script = _make_script(4, 10.0, cta="")
        errors = _validate_script_structure(script, profile)
        assert any("Missing CTA" in e for e in errors)

    def test_empty_narration(self):
        profile = get_channel_profile(Channel.UNKNOWN_FACTS)
        scenes = [_make_scene(1), _make_scene(2, narration=""), _make_scene(3)]
        script = Script(title="T", hook="H", scenes=scenes, cta="C")
        script.compute_duration()
        errors = _validate_script_structure(script, profile)
        assert any("Scene 2: empty narration" in e for e in errors)

    def test_empty_visual_description(self):
        profile = get_channel_profile(Channel.UNKNOWN_FACTS)
        scenes = [_make_scene(1), _make_scene(2, visual_description=""), _make_scene(3)]
        script = Script(title="T", hook="H", scenes=scenes, cta="C")
        script.compute_duration()
        errors = _validate_script_structure(script, profile)
        assert any("Scene 2: empty visual" in e for e in errors)

    def test_series_allows_more_scenes(self):
        """Series allows up to 6 scenes."""
        profile = get_channel_profile(Channel.SERIES)
        script = _make_script(6, 10.0)
        errors = _validate_script_structure(script, profile)
        scene_errors = [e for e in errors if "scenes" in e.lower()]
        assert scene_errors == []


class TestNullNormalization:
    """Test that LLM null values are handled before Pydantic validation."""

    def test_null_text_overlay_becomes_empty_string(self):
        """Simulate what script.py normalization does."""
        raw = {
            "scene_number": 1,
            "duration_seconds": 5.0,
            "narration": "Hello",
            "visual_description": "Wide shot",
            "text_overlay": None,  # LLM returns null
            "music_cue": None,
        }
        for f in ("text_overlay", "music_cue"):
            if raw.get(f) is None:
                raw[f] = ""
        scene = ScriptScene(**raw)
        assert scene.text_overlay == ""
        assert scene.music_cue == ""

    def test_null_lists_become_empty(self):
        raw = {
            "scene_number": 1,
            "duration_seconds": 5.0,
            "narration": "Hello",
            "visual_description": "Wide shot",
            "characters_present": None,
            "objects_present": None,
        }
        for f in ("characters_present", "objects_present"):
            if not isinstance(raw.get(f), list):
                raw[f] = []
        scene = ScriptScene(**raw)
        assert scene.characters_present == []
        assert scene.objects_present == []

    def test_missing_scene_number_gets_default(self):
        raw = {
            "duration_seconds": 5.0,
            "narration": "Hello",
            "visual_description": "Wide shot",
        }
        if raw.get("scene_number") is None:
            raw["scene_number"] = 1
        scene = ScriptScene(**raw)
        assert scene.scene_number == 1

    def test_missing_duration_gets_default(self):
        raw = {
            "scene_number": 1,
            "narration": "Hello",
            "visual_description": "Wide shot",
        }
        if raw.get("duration_seconds") is None:
            raw["duration_seconds"] = 5.0
        scene = ScriptScene(**raw)
        assert scene.duration_seconds == 5.0
