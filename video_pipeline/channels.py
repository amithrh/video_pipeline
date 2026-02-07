"""Channel profiles that drive all pipeline behavior."""

from __future__ import annotations

from pydantic import BaseModel
from video_pipeline.models import Channel


class VoiceProfile(BaseModel):
    provider: str = "elevenlabs"
    voice_id: str = ""
    style: str = "dramatic"
    speed: float = 1.0


class ChannelProfile(BaseModel):
    channel: Channel
    display_name: str
    description: str

    # Content
    tone: str
    pacing: str  # "fast", "medium", "slow"
    target_duration_seconds: tuple[int, int]  # (min, max)
    hook_style: str

    # Voice
    voice: VoiceProfile

    # Visuals
    visual_style: str
    preferred_video_provider: str = "veo"
    preferred_image_provider: str = "imagen"

    # Review thresholds
    script_threshold: float = 7.0
    audio_threshold: float = 7.0
    visual_threshold: float = 7.0

    # Platform
    hashtag_prefix: list[str] = []


CHANNEL_PROFILES: dict[Channel, ChannelProfile] = {
    Channel.UNKNOWN_FACTS: ChannelProfile(
        channel=Channel.UNKNOWN_FACTS,
        display_name="Unknown Facts",
        description="Viral stories, compelling claims, dramatic narration",
        tone="dramatic, conspiratorial, awe-inspiring",
        pacing="fast",
        target_duration_seconds=(30, 60),
        hook_style="shocking question or bold claim in first 2 seconds",
        voice=VoiceProfile(voice_id="VR6AewLTigWG4xSOukaG", style="dramatic", speed=1.1),
        visual_style="cinematic, dark moody lighting, dramatic reveals",
        script_threshold=7.5,
        hashtag_prefix=["#facts", "#didyouknow", "#unknown", "#viral"],
    ),
    Channel.AI_NEWS: ChannelProfile(
        channel=Channel.AI_NEWS,
        display_name="AI News",
        description="AI tools, tutorials, news in bite-sized format",
        tone="enthusiastic, informative, accessible",
        pacing="medium",
        target_duration_seconds=(30, 90),
        hook_style="exciting announcement or 'you need to know this' opener",
        voice=VoiceProfile(voice_id="21m00Tcm4TlvDq8ikWAM", style="conversational", speed=1.0),
        visual_style="clean tech aesthetic, screen recordings, UI demos",
        script_threshold=7.0,
        hashtag_prefix=["#ai", "#tech", "#ainews", "#artificialintelligence"],
    ),
    Channel.SERIES: ChannelProfile(
        channel=Channel.SERIES,
        display_name="Series",
        description="Episodic Netflix-style shorts, thriller/drama",
        tone="suspenseful, cinematic, emotionally gripping",
        pacing="slow",
        target_duration_seconds=(45, 90),
        hook_style="mid-action cold open, cliffhanger from previous episode",
        voice=VoiceProfile(voice_id="nPczCjzI2devNBz1zQrb", style="cinematic narrator", speed=0.95),
        visual_style="filmic, high contrast, noir lighting, close-ups",
        script_threshold=8.0,
        hashtag_prefix=["#series", "#thriller", "#drama", "#shortfilm"],
    ),
}


def get_channel_profile(channel: Channel) -> ChannelProfile:
    return CHANNEL_PROFILES[channel]
