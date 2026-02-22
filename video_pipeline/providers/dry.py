"""Dry-run mock providers that return plausible fake data without API calls."""

from __future__ import annotations

import json
from pathlib import Path

from video_pipeline.models import CostEntry
from video_pipeline.providers.base import LLMProvider, TTSProvider, VideoProvider, ImageProvider


class DryLLMProvider(LLMProvider):
    name = "dry_llm"

    async def generate(self, prompt: str, system: str = "", max_tokens: int = 4096) -> tuple[str, CostEntry]:
        return "[DRY RUN] Generated text response.", CostEntry(provider="dry", operation="llm", cost_usd=0)

    async def generate_json(self, prompt: str, system: str = "", max_tokens: int = 4096) -> tuple[dict, CostEntry]:
        # Parse intent from prompt to return appropriate mock data
        prompt_lower = prompt.lower()

        if "rubric" in prompt_lower or "content to review" in prompt_lower:
            data = {
                "score": 8.0,
                "passed": True,
                "feedback": "Good quality content. Hook is strong, pacing is appropriate.",
                "suggestions": ["Consider adding more visual variety"],
                "rubric_scores": {
                    "hook": 8.5, "pacing": 7.5, "clarity": 8.0, "engagement": 8.0,
                    "cta": 7.5, "accuracy": 8.0, "visual_potential": 8.0, "realism": 7.5,
                    "storytelling": 8.0, "cliffhanger": 8.0, "emotion": 7.5,
                    "cinematography": 8.0, "character_consistency": 7.5,
                    "timing": 7.5, "energy": 7.5, "tone_match": 8.0, "emotional_range": 7.5,
                    "quality": 8.0, "relevance": 8.0, "style_consistency": 7.5, "composition": 8.0,
                    "sync": 8.0, "overall_quality": 8.0, "ending": 8.0,
                },
            }
        elif "visual bible" in prompt_lower:
            data = {
                "overall_style": "documentary realism with dramatic lighting",
                "reference_directors": ["David Fincher", "Denis Villeneuve"],
                "color_palette": {
                    "primary": "#1a1a2e",
                    "secondary": "#16213e",
                    "accent": "#e94560",
                    "shadows": "#0f0f1a",
                    "highlights": "#f5f5dc",
                    "description": "dark teal with crimson accents",
                },
                "lighting": {
                    "key_light": "soft overhead, slightly camera-left",
                    "fill_light": "minimal, 2-stop under key",
                    "mood": "dramatic chiaroscuro",
                    "time_of_day": "dusk",
                    "practical_sources": "ambient window light",
                },
                "characters": [
                    {
                        "name": "Narrator",
                        "appearance": "mid-30s male, short dark hair, medium build, angular jawline",
                        "clothing": "dark navy jacket, grey crew neck shirt",
                        "distinguishing_features": "thin-rimmed glasses, subtle stubble",
                        "color_associations": ["#1a1a2e", "#e94560"],
                    }
                ],
                "objects": [
                    {
                        "name": "Ancient Map",
                        "description": "aged parchment, faded ink, torn edges, roughly A3 size",
                        "first_scene": 1,
                    }
                ],
                "environments": [
                    {
                        "name": "Research Lab",
                        "description": "dimly lit room with monitor glow, stacked papers, cork board with pinned photos",
                        "color_temperature": "cool",
                        "texture_notes": "scratched desk surface, dusty shelves, fluorescent hum",
                    }
                ],
                "texture_keywords": ["film grain", "subtle lens flare", "shallow depth of field"],
                "negative_prompt": "cartoon, anime, oversaturated, flat lighting, plastic skin",
            }
        elif "cinematographer" in prompt_lower or "shot-by-shot" in prompt_lower:
            data = {
                "shots": [
                    {
                        "scene_number": 1,
                        "shot_type": "extreme_close_up",
                        "camera_movement": "static",
                        "camera_angle": "eye_level",
                        "focal_length": "85mm",
                        "depth_of_field": "shallow",
                        "composition": "rule of thirds",
                        "transition_in": "fade_from_black",
                        "transition_out": "cut",
                    },
                    {
                        "scene_number": 2,
                        "shot_type": "wide",
                        "camera_movement": "slow_push_in",
                        "camera_angle": "eye_level",
                        "focal_length": "35mm",
                        "depth_of_field": "deep",
                        "composition": "centered",
                        "transition_in": "cut",
                        "transition_out": "cut",
                    },
                    {
                        "scene_number": 3,
                        "shot_type": "close_up",
                        "camera_movement": "static",
                        "camera_angle": "low_angle",
                        "focal_length": "50mm",
                        "depth_of_field": "shallow",
                        "composition": "rule of thirds",
                        "transition_in": "dissolve",
                        "transition_out": "fade_to_black",
                    },
                ],
                "overall_movement_style": "Deliberate and controlled, static holds with purposeful push-ins on reveals",
                "editing_rhythm": "Quick cuts 3-4s, holds on reveals 1.5s",
            }
        elif "write a script" in prompt_lower or "write 3-5 scenes" in prompt_lower:
            data = {
                "title": "Dry Run Script",
                "hook": "You won't believe what happened next...",
                "scenes": [
                    {
                        "scene_number": 1,
                        "duration_seconds": 5.0,
                        "narration": "This is the opening scene narration.",
                        "visual_description": "Wide establishing shot of a mysterious location.",
                        "text_overlay": "DID YOU KNOW?",
                        "music_cue": "suspenseful",
                    },
                    {
                        "scene_number": 2,
                        "duration_seconds": 10.0,
                        "narration": "The story unfolds with dramatic revelations.",
                        "visual_description": "Close-up dramatic reveal with moody lighting.",
                        "text_overlay": "",
                        "music_cue": "building tension",
                    },
                    {
                        "scene_number": 3,
                        "duration_seconds": 8.0,
                        "narration": "And that's what makes this so incredible.",
                        "visual_description": "Cinematic wide shot, sunset backdrop.",
                        "text_overlay": "FOLLOW FOR MORE",
                        "music_cue": "resolution",
                    },
                ],
                "cta": "Follow for more unknown facts!",
                "tone": "dramatic",
            }
        elif "research" in prompt_lower or "trend" in prompt_lower:
            data = {
                "trends": ["trending topic 1", "trending topic 2"],
                "hooks": ["Did you know...", "You won't believe..."],
                "audience_notes": "General audience, ages 18-35",
                "style_notes": "Fast-paced, dramatic reveals",
                "insights": [],
            }
        elif "caption" in prompt_lower or "export" in prompt_lower:
            data = {
                "caption": "You won't believe this! 🤯",
                "hashtags": ["#facts", "#viral", "#didyouknow"],
            }
        else:
            data = {"result": "dry run response", "status": "ok"}

        return data, CostEntry(provider="dry", operation="llm", cost_usd=0)


class DryTTSProvider(TTSProvider):
    name = "dry_tts"

    async def synthesize(
        self, text: str, voice_id: str, output_path: str, speed: float = 1.0
    ) -> tuple[float, CostEntry]:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"[DRY RUN AUDIO]")
        word_count = len(text.split())
        duration = (word_count / 150) * 60 / speed
        return duration, CostEntry(provider="dry", operation="tts", cost_usd=0)


class DryVideoProvider(VideoProvider):
    name = "dry_video"

    async def generate(self, prompt: str, duration_seconds: float, output_path: str) -> CostEntry:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"[DRY RUN VIDEO]")
        return CostEntry(provider="dry", operation="video", cost_usd=0)


class DryImageProvider(ImageProvider):
    name = "dry_image"

    async def generate(self, prompt: str, output_path: str, aspect_ratio: str = "9:16") -> CostEntry:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"[DRY RUN IMAGE]")
        return CostEntry(provider="dry", operation="image", cost_usd=0)
