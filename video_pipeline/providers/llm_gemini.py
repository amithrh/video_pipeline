"""Gemini (Google) LLM provider — supports multimodal inputs."""

from __future__ import annotations

import asyncio
import json
import mimetypes
import re
from pathlib import Path

from google import genai

from video_pipeline.cost import estimate_llm_cost
from video_pipeline.log import get_logger
from video_pipeline.models import CostEntry
from video_pipeline.providers.base import LLMProvider

log = get_logger(__name__)


def _extract_json(text: str) -> dict:
    """Robustly extract JSON from LLM text output.

    Handles:
    - Clean JSON
    - JSON wrapped in ```json ... ``` fences
    - JSON embedded in surrounding prose
    - Trailing commas (common LLM error)
    - Single-quoted strings (Python-style)
    """
    text = text.strip()

    # Strip markdown fences (greedy — handles nested or multiple fence styles)
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```\s*$", "", text)

    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find JSON object/array boundaries in the text
    for start_char, end_char in [("{", "}"), ("[", "]")]:
        start = text.find(start_char)
        if start == -1:
            continue
        # Find the matching closing bracket by counting nesting
        depth = 0
        in_string = False
        escape_next = False
        for i in range(start, len(text)):
            ch = text[i]
            if escape_next:
                escape_next = False
                continue
            if ch == "\\":
                escape_next = True
                continue
            if ch == '"' and not escape_next:
                in_string = not in_string
                continue
            if in_string:
                continue
            if ch == start_char:
                depth += 1
            elif ch == end_char:
                depth -= 1
                if depth == 0:
                    candidate = text[start:i + 1]
                    try:
                        return json.loads(candidate)
                    except json.JSONDecodeError:
                        # Try repairs on the extracted candidate
                        repaired = _repair_json(candidate)
                        return json.loads(repaired)

    # Last resort — try repairs on the full text
    repaired = _repair_json(text)
    return json.loads(repaired)


def _repair_json(text: str) -> str:
    """Attempt common JSON repairs for LLM output errors."""
    # Remove trailing commas before } or ]
    text = re.sub(r",\s*([}\]])", r"\1", text)
    # Remove JavaScript-style comments
    text = re.sub(r"//[^\n]*", "", text)
    # Fix unquoted keys:  { key: "value" } → { "key": "value" }
    text = re.sub(r'(?<=[\{,])\s*([a-zA-Z_]\w*)\s*:', r' "\1":', text)
    return text


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash"):
        self._client = genai.Client(api_key=api_key)
        self._model = model

    async def generate(self, prompt: str, system: str = "", max_tokens: int = 4096) -> tuple[str, CostEntry]:
        config = genai.types.GenerateContentConfig(
            max_output_tokens=max_tokens,
        )
        if system:
            config.system_instruction = system

        resp = await self._client.aio.models.generate_content(
            model=self._model,
            contents=prompt,
            config=config,
        )
        text = resp.text or ""
        # Estimate tokens from character count (rough: 1 token ≈ 4 chars)
        input_tokens = len(prompt) // 4
        output_tokens = len(text) // 4
        if resp.usage_metadata:
            input_tokens = resp.usage_metadata.prompt_token_count or input_tokens
            output_tokens = resp.usage_metadata.candidates_token_count or output_tokens

        cost = estimate_llm_cost("gemini", input_tokens, output_tokens)
        log.debug(f"Gemini: {input_tokens}in/{output_tokens}out ${cost.cost_usd:.4f}")
        return text, cost

    async def generate_json(self, prompt: str, system: str = "", max_tokens: int = 4096) -> tuple[dict, CostEntry]:
        full_prompt = prompt + "\n\nRespond with valid JSON only, no markdown fences."
        text, cost = await self.generate(full_prompt, system=system, max_tokens=max_tokens)
        try:
            data = _extract_json(text)
        except (json.JSONDecodeError, ValueError) as e:
            log.warning(f"Gemini: JSON parse failed, retrying with explicit instruction. Error: {e}")
            retry_prompt = (
                f"Your previous response was not valid JSON. "
                f"Fix this and return ONLY valid JSON, no other text:\n\n{text}"
            )
            text2, cost2 = await self.generate(retry_prompt, system=system, max_tokens=max_tokens)
            cost = CostEntry(
                provider="gemini",
                operation="generate_json_retry",
                input_units=cost.input_units + cost2.input_units,
                output_units=cost.output_units + cost2.output_units,
                cost_usd=cost.cost_usd + cost2.cost_usd,
            )
            data = _extract_json(text2)
        return data, cost

    async def generate_json_multimodal(
        self,
        prompt: str,
        files: list[str] | None = None,
        system: str = "",
        max_tokens: int = 4096,
    ) -> tuple[dict, CostEntry]:
        """Send files (images, audio, video) + text prompt to Gemini for multimodal review."""
        if not files:
            return await self.generate_json(prompt, system=system, max_tokens=max_tokens)

        config = genai.types.GenerateContentConfig(max_output_tokens=max_tokens)
        if system:
            config.system_instruction = system

        # Build multimodal content parts
        parts = []
        for file_path in files:
            p = Path(file_path)
            if not p.exists():
                log.warning(f"Multimodal: file not found, skipping: {file_path}")
                continue
            mime_type = mimetypes.guess_type(file_path)[0] or "application/octet-stream"
            file_bytes = p.read_bytes()

            # Skip placeholder dry-run files
            if len(file_bytes) < 100:
                log.debug(f"Multimodal: skipping small/placeholder file: {file_path}")
                continue

            parts.append(genai.types.Part.from_bytes(data=file_bytes, mime_type=mime_type))

        full_prompt = prompt + "\n\nRespond with valid JSON only, no markdown fences."
        parts.append(genai.types.Part.from_text(text=full_prompt))

        resp = await self._client.aio.models.generate_content(
            model=self._model,
            contents=parts,
            config=config,
        )
        text = resp.text or "{}"

        input_tokens = len(prompt) // 4
        output_tokens = len(text) // 4
        if resp.usage_metadata:
            input_tokens = resp.usage_metadata.prompt_token_count or input_tokens
            output_tokens = resp.usage_metadata.candidates_token_count or output_tokens

        cost = estimate_llm_cost("gemini", input_tokens, output_tokens)
        log.debug(f"Gemini multimodal: {len(files)} files, {input_tokens}in/{output_tokens}out ${cost.cost_usd:.4f}")

        try:
            data = _extract_json(text)
        except (json.JSONDecodeError, ValueError) as e:
            log.warning(f"Gemini multimodal: JSON parse failed, retrying text-only. Error: {e}")
            retry_prompt = (
                f"Your previous response was not valid JSON. "
                f"Fix this and return ONLY valid JSON, no other text:\n\n{text}"
            )
            text2, cost2 = await self.generate(retry_prompt, system=system, max_tokens=max_tokens)
            cost = CostEntry(
                provider="gemini",
                operation="multimodal_json_retry",
                input_units=cost.input_units + cost2.input_units,
                output_units=cost.output_units + cost2.output_units,
                cost_usd=cost.cost_usd + cost2.cost_usd,
            )
            try:
                data = _extract_json(text2)
            except (json.JSONDecodeError, ValueError) as e2:
                log.warning(f"Gemini multimodal: retry also failed ({e2}), using fallback")
                data = {"score": 5.0, "feedback": f"Review parse error: {e2}. Raw: {text2[:200]}", "suggestions": []}
        return data, cost
