"""Claude (Anthropic) LLM provider."""

from __future__ import annotations

import json
import re

import anthropic

from video_pipeline.cost import estimate_llm_cost
from video_pipeline.log import get_logger
from video_pipeline.models import CostEntry
from video_pipeline.providers.base import LLMProvider

log = get_logger(__name__)


class ClaudeProvider(LLMProvider):
    name = "claude"

    def __init__(self, api_key: str, model: str = "claude-sonnet-4-5-20250929"):
        self._client = anthropic.AsyncAnthropic(api_key=api_key)
        self._model = model

    async def generate(self, prompt: str, system: str = "", max_tokens: int = 4096) -> tuple[str, CostEntry]:
        kwargs: dict = {"model": self._model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
        if system:
            kwargs["system"] = system

        resp = await self._client.messages.create(**kwargs)
        text = resp.content[0].text
        cost = estimate_llm_cost("claude", resp.usage.input_tokens, resp.usage.output_tokens)
        log.debug(f"Claude: {resp.usage.input_tokens}in/{resp.usage.output_tokens}out ${cost.cost_usd:.4f}")
        return text, cost

    async def generate_json(self, prompt: str, system: str = "", max_tokens: int = 4096) -> tuple[dict, CostEntry]:
        full_prompt = prompt + "\n\nRespond with valid JSON only, no markdown fences."
        text, cost = await self.generate(full_prompt, system=system, max_tokens=max_tokens)
        # Strip markdown fences if present
        text = text.strip()
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        return json.loads(text), cost
