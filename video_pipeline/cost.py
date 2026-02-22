"""Cost tracking utilities for provider calls."""

from __future__ import annotations

from video_pipeline.models import CostEntry, PipelineRun

# Approximate costs per unit (USD), refreshed for current public pricing.
# NOTE:
# - These are estimation defaults for planning/monitoring, not billing truth.
# - Values should be revisited when model/provider selections change.
COST_TABLE = {
    # LLM — cost per 1K tokens
    "claude_input": 0.003,
    "claude_output": 0.015,
    # Gemini 2.5 Flash (<=200k token tier): $0.30/M input, $2.50/M output
    "gemini_input": 0.00030,
    "gemini_output": 0.00250,
    # TTS — cost per character
    # ElevenLabs Multilingual v2 additional characters vary by plan; mid-tier estimate.
    "elevenlabs_char": 0.00022,
    # Hume TTS (Growth pricing reference)
    "hume_char": 0.00005,
    # Video — cost per second
    # Veo 2 pricing
    "veo_second": 0.35,
    # Optional reference rates for planning future routing
    "veo3_fast_second": 0.15,
    "veo3_second": 0.40,
    "runway_gen4_turbo_second": 0.05,
    "runway_gen45_second": 0.12,
    "luma_ray_flash2_second": 0.048,
    "luma_ray2_second": 0.142,
    # Image — cost per image
    "imagen_image": 0.02,
}


def estimate_llm_cost(provider: str, input_tokens: int, output_tokens: int) -> CostEntry:
    if provider == "claude":
        cost = (input_tokens / 1000) * COST_TABLE["claude_input"] + \
               (output_tokens / 1000) * COST_TABLE["claude_output"]
    elif provider == "gemini":
        cost = (input_tokens / 1000) * COST_TABLE["gemini_input"] + \
               (output_tokens / 1000) * COST_TABLE["gemini_output"]
    else:
        cost = 0.0

    return CostEntry(
        provider=provider,
        operation="llm",
        input_units=input_tokens,
        output_units=output_tokens,
        cost_usd=round(cost, 6),
    )


def estimate_tts_cost(provider: str, char_count: int) -> CostEntry:
    rate = COST_TABLE.get(f"{provider}_char", 0.0)
    return CostEntry(
        provider=provider,
        operation="tts",
        input_units=char_count,
        cost_usd=round(char_count * rate, 6),
    )


def estimate_video_cost(provider: str, duration_seconds: float) -> CostEntry:
    rate = COST_TABLE.get(f"{provider}_second", 0.0)
    return CostEntry(
        provider=provider,
        operation="video",
        input_units=duration_seconds,
        cost_usd=round(duration_seconds * rate, 6),
    )


def estimate_image_cost(provider: str, count: int = 1) -> CostEntry:
    rate = COST_TABLE.get(f"{provider}_image", 0.0)
    return CostEntry(
        provider=provider,
        operation="image",
        input_units=count,
        cost_usd=round(count * rate, 6),
    )


def format_cost_summary(run: PipelineRun) -> str:
    lines = [f"Total cost: ${run.total_cost_usd:.4f}"]
    by_provider: dict[str, float] = {}
    for c in run.costs:
        by_provider[c.provider] = by_provider.get(c.provider, 0) + c.cost_usd
    for provider, cost in sorted(by_provider.items()):
        lines.append(f"  {provider}: ${cost:.4f}")
    return "\n".join(lines)
