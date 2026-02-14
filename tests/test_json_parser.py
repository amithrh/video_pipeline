"""Tests for robust JSON extraction from LLM output."""

import pytest
from video_pipeline.providers.llm_gemini import _extract_json, _repair_json


class TestExtractJson:
    """Test _extract_json handles all common LLM output patterns."""

    def test_clean_json(self):
        assert _extract_json('{"a": 1}') == {"a": 1}

    def test_json_array(self):
        assert _extract_json('[1, 2, 3]') == [1, 2, 3]

    def test_markdown_fences(self):
        text = '```json\n{"a": 1}\n```'
        assert _extract_json(text) == {"a": 1}

    def test_markdown_fences_no_lang(self):
        text = '```\n{"a": 1}\n```'
        assert _extract_json(text) == {"a": 1}

    def test_prose_before_json(self):
        text = 'Here is your response:\n{"a": 1}'
        assert _extract_json(text) == {"a": 1}

    def test_prose_after_json(self):
        text = '{"a": 1}\nHope that helps!'
        assert _extract_json(text) == {"a": 1}

    def test_prose_surrounding_json(self):
        text = 'Sure thing! Here:\n{"scenes": [{"n": 1}]}\nLet me know if you need more.'
        result = _extract_json(text)
        assert result == {"scenes": [{"n": 1}]}

    def test_trailing_comma_object(self):
        text = '{"a": 1, "b": 2,}'
        assert _extract_json(text) == {"a": 1, "b": 2}

    def test_trailing_comma_array(self):
        text = '{"items": [1, 2, 3,]}'
        assert _extract_json(text) == {"items": [1, 2, 3]}

    def test_nested_trailing_commas(self):
        text = '{"scenes": [{"n": 1,}, {"n": 2,},],}'
        result = _extract_json(text)
        assert len(result["scenes"]) == 2

    def test_whitespace_padding(self):
        text = '  \n  {"a": 1}  \n  '
        assert _extract_json(text) == {"a": 1}

    def test_deeply_nested(self):
        text = '{"a": {"b": {"c": [1, 2, {"d": true}]}}}'
        result = _extract_json(text)
        assert result["a"]["b"]["c"][2]["d"] is True

    def test_empty_object(self):
        assert _extract_json("{}") == {}

    def test_invalid_json_raises(self):
        with pytest.raises((ValueError, Exception)):
            _extract_json("not json at all")

    def test_real_script_output(self):
        """Simulate a real LLM script response."""
        text = """Here's the script:

```json
{
    "title": "The Brave Dog",
    "hook": "You won't believe this",
    "scenes": [
        {
            "scene_number": 1,
            "duration_seconds": 5.0,
            "narration": "In a small town...",
            "visual_description": "Wide shot, dramatic",
            "text_overlay": null,
            "music_cue": "dramatic"
        }
    ],
    "cta": "Follow for more",
    "tone": "dramatic"
}
```

This script follows the viral formula."""
        result = _extract_json(text)
        assert result["title"] == "The Brave Dog"
        assert len(result["scenes"]) == 1


class TestRepairJson:
    """Test _repair_json fixes common LLM errors."""

    def test_trailing_comma_removed(self):
        text = '{"a": 1,}'
        assert '"a": 1}' in _repair_json(text)

    def test_javascript_comments_removed(self):
        text = '{"a": 1} // this is a comment'
        repaired = _repair_json(text)
        assert "//" not in repaired

    def test_unquoted_keys(self):
        text = '{score: 8.5, feedback: "good"}'
        repaired = _repair_json(text)
        assert '"score"' in repaired
        assert '"feedback"' in repaired
