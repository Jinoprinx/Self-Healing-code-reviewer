"""Provider-agnostic LLM client with automatic fallback and model tiering."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Any

from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from reviewer.config import LLMProvider, Settings, get_settings
from reviewer.logging import get_logger
from reviewer.models import TokenUsage

logger = get_logger(__name__)

# Model cost maps (input/output price per token)
_PRICING: dict[str, dict[str, float]] = {
    "claude-sonnet-4-20250514": {
        "input": 3.00 / 1_000_000,
        "output": 15.00 / 1_000_000,
    },
    "claude-3-5-haiku-20241022": {
        "input": 0.80 / 1_000_000,
        "output": 4.00 / 1_000_000,
    },
    "gpt-4o": {
        "input": 2.50 / 1_000_000,
        "output": 10.00 / 1_000_000,
    },
    "gpt-4o-mini": {
        "input": 0.15 / 1_000_000,
        "output": 0.60 / 1_000_000,
    },
}


def _calculate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    pricing = _PRICING.get(model)
    if pricing is None:
        return 0.0
    return (input_tokens * pricing["input"]) + (output_tokens * pricing["output"])


# Default pre-canned responses for Demo Mode
_DEMO_RESPONSES = {
    "auditor": {
        "suggestions": [
            {
                "file_path": "src/reviewer/utils.py",
                "line_number": 12,
                "severity": "style",
                "violation_rule": "pep8_naming",
                "description": "The function name 'parsePRDiff' violates PEP8 snake_case rules. Rename it to 'parse_pr_diff'.",
                "target_code": "def parsePRDiff(diff_text):",
                "suggested_code": "def parse_pr_diff(diff_text):"
            },
            {
                "file_path": "src/reviewer/database.py",
                "line_number": 45,
                "severity": "security",
                "violation_rule": "security_sql_injection",
                "description": "SQL query formatting using dynamic string concatenation represents a high risk SQL injection vulnerability. Use SQLAlchemy parametrized statements.",
                "target_code": "query = f\"SELECT * FROM pull_requests WHERE repo_name = '{repo_name}'\"\nresult = await session.execute(text(query))",
                "suggested_code": "query = select(PullRequestRecord).where(PullRequestRecord.repo_name == repo_name)\nresult = await session.execute(query)"
            }
        ]
    },
    "generator": {
        "file_path": "tests/test_utils.py",
        "test_code": """import pytest
from reviewer.utils import parse_pr_diff

def test_parse_pr_diff_empty():
    \"\"\"Verify behavior on empty git diff text.\"\"\"
    result = parse_pr_diff("")
    assert len(result) == 0

def test_parse_pr_diff_valid():
    \"\"\"Verify correct parsing of a standard diff block.\"\"\"
    diff = \"\"\"diff --git a/math.py b/math.py
index e69de29..8f3484f 100644
--- a/math.py
+++ b/math.py
@@ -1,3 +1,3 @@
-def add(a, b):
-    return a-b
+def add(a, b):
+    return a+b
\"\"\"
    files = parse_pr_diff(diff)
    assert len(files) == 1
    assert files[0]['file_path'] == "math.py"
"""
    }
}


class LLMClient:
    """Provider-agnostic LLM wrapper with token cost mapping and OpenAI fallback."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.is_demo = self.settings.is_demo
        
        self._anthropic_client: Any | None = None
        self._openai_client: Any | None = None

        if self.is_demo:
            logger.info("llm_client_init", mode="demo")
        else:
            logger.info(
                "llm_client_init",
                mode="production",
                primary=self.settings.llm_primary_provider.value,
                fallback=self.settings.llm_fallback_provider.value,
            )

    def _get_anthropic_client(self) -> Any:
        if self._anthropic_client is None:
            import anthropic
            api_key = self.settings.anthropic_api_key.get_secret_value()
            if not api_key:
                raise ValueError("Anthropic API key is not configured")
            self._anthropic_client = anthropic.AsyncAnthropic(api_key=api_key)
        return self._anthropic_client

    def _get_openai_client(self) -> Any:
        if self._openai_client is None:
            import openai
            api_key = self.settings.openai_api_key.get_secret_value()
            if not api_key:
                raise ValueError("OpenAI API key is not configured")
            self._openai_client = openai.AsyncOpenAI(api_key=api_key)
        return self._openai_client

    async def call_fast(
        self,
        prompt: str,
        system: str = "",
        *,
        json_mode: bool = False,
        agent_name: str = "",
        operation: str = "",
    ) -> tuple[str, TokenUsage]:
        """Call fast tier model (Haiku / GPT-4o-mini)."""
        return await self._call_with_fallback(
            prompt=prompt,
            system=system,
            tier="fast",
            json_mode=json_mode,
            agent_name=agent_name,
            operation=operation,
        )

    async def call_primary(
        self,
        prompt: str,
        system: str = "",
        *,
        json_mode: bool = False,
        agent_name: str = "",
        operation: str = "",
    ) -> tuple[str, TokenUsage]:
        """Call primary tier model (Sonnet / GPT-4o)."""
        return await self._call_with_fallback(
            prompt=prompt,
            system=system,
            tier="primary",
            json_mode=json_mode,
            agent_name=agent_name,
            operation=operation,
        )

    async def call_structured(
        self,
        prompt: str,
        system: str = "",
        *,
        tier: str = "primary",
        agent_name: str = "",
        operation: str = "",
    ) -> tuple[dict[str, Any], TokenUsage]:
        """Request structured JSON, clean formatting, and parse output."""
        if tier == "fast":
            raw, usage = await self.call_fast(
                prompt=prompt,
                system=system,
                json_mode=True,
                agent_name=agent_name,
                operation=operation,
            )
        else:
            raw, usage = await self.call_primary(
                prompt=prompt,
                system=system,
                json_mode=True,
                agent_name=agent_name,
                operation=operation,
            )

        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines)

        parsed = json.loads(cleaned)
        return parsed, usage

    async def _call_with_fallback(
        self,
        prompt: str,
        system: str,
        tier: str,
        *,
        json_mode: bool = False,
        agent_name: str = "",
        operation: str = "",
    ) -> tuple[str, TokenUsage]:
        if self.is_demo:
            # Simulate latency and load pre-canned response
            await asyncio_sleep(0.5)
            model = "claude-3-5-haiku-20241022" if tier == "fast" else "claude-sonnet-4-20250514"
            
            # Select demo data based on agent name
            data = _DEMO_RESPONSES.get(agent_name, {"text": "Pre-canned review log content."})
            text_val = json.dumps(data) if json_mode else str(data.get("test_code", data))
            
            usage = TokenUsage(
                model=model,
                provider="anthropic",
                input_tokens=150,
                output_tokens=300,
                total_tokens=450,
                cost_usd=_calculate_cost(model, 150, 300),
                agent_name=agent_name,
                operation=operation
            )
            return text_val, usage

        primary = self.settings.llm_primary_provider
        fallback = self.settings.llm_fallback_provider

        try:
            return await self._call_provider(
                provider=primary,
                prompt=prompt,
                system=system,
                tier=tier,
                json_mode=json_mode,
                agent_name=agent_name,
                operation=operation,
            )
        except Exception as exc:
            logger.warning(
                "llm_primary_provider_failed_falling_back",
                primary=primary.value,
                fallback=fallback.value,
                error=str(exc),
                tier=tier
            )
            if fallback == primary:
                raise
            return await self._call_provider(
                provider=fallback,
                prompt=prompt,
                system=system,
                tier=tier,
                json_mode=json_mode,
                agent_name=agent_name,
                operation=operation,
            )

    async def _call_provider(
        self,
        provider: LLMProvider,
        prompt: str,
        system: str,
        tier: str,
        json_mode: bool,
        agent_name: str,
        operation: str,
    ) -> tuple[str, TokenUsage]:
        if provider == LLMProvider.ANTHROPIC:
            return await self._call_anthropic(
                prompt=prompt, system=system, tier=tier, json_mode=json_mode, agent_name=agent_name, operation=operation
            )
        return await self._call_openai(
            prompt=prompt, system=system, tier=tier, json_mode=json_mode, agent_name=agent_name, operation=operation
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    async def _call_anthropic(
        self,
        prompt: str,
        system: str,
        tier: str,
        json_mode: bool,
        agent_name: str,
        operation: str,
    ) -> tuple[str, TokenUsage]:
        client = self._get_anthropic_client()
        model = (
            "claude-3-5-haiku-20241022"
            if tier == "fast"
            else "claude-sonnet-4-20250514"
        )
        
        effective_system = system
        if json_mode:
            effective_system = f"{system}\n\nYou MUST respond with valid JSON only. No explanations, no markdown code blocks."

        start = time.monotonic()
        response = await client.messages.create(
            model=model,
            max_tokens=4096,
            system=effective_system or "You are a helpful assistant.",
            messages=[{"role": "user", "content": prompt}],
        )
        elapsed_ms = (time.monotonic() - start) * 1000
        text = response.content[0].text

        input_tokens = response.usage.input_tokens
        output_tokens = response.usage.output_tokens
        total_tokens = input_tokens + output_tokens
        cost = _calculate_cost(model, input_tokens, output_tokens)

        usage = TokenUsage(
            model=model,
            provider="anthropic",
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            cost_usd=cost,
            agent_name=agent_name,
            operation=operation
        )

        logger.info(
            "llm_call_complete",
            provider="anthropic",
            model=model,
            tier=tier,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=round(cost, 6),
            elapsed_ms=round(elapsed_ms, 1),
            agent_name=agent_name,
            operation=operation
        )
        return text, usage

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    async def _call_openai(
        self,
        prompt: str,
        system: str,
        tier: str,
        json_mode: bool,
        agent_name: str,
        operation: str,
    ) -> tuple[str, TokenUsage]:
        client = self._get_openai_client()
        model = "gpt-4o-mini" if tier == "fast" else "gpt-4o"

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        start = time.monotonic()
        response = await client.chat.completions.create(
            model=model,
            messages=messages,
            response_format={"type": "json_object"} if json_mode else None,
            max_tokens=4096,
        )
        elapsed_ms = (time.monotonic() - start) * 1000
        text = response.choices[0].message.content or ""

        input_tokens = response.usage.prompt_tokens if response.usage else 0
        output_tokens = response.usage.completion_tokens if response.usage else 0
        total_tokens = input_tokens + output_tokens
        cost = _calculate_cost(model, input_tokens, output_tokens)

        usage = TokenUsage(
            model=model,
            provider="openai",
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            cost_usd=cost,
            agent_name=agent_name,
            operation=operation
        )

        logger.info(
            "llm_call_complete",
            provider="openai",
            model=model,
            tier=tier,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=round(cost, 6),
            elapsed_ms=round(elapsed_ms, 1),
            agent_name=agent_name,
            operation=operation
        )
        return text, usage


# Helper to avoid direct asyncio imports for sleep in wrapper
import asyncio
async def asyncio_sleep(delay: float) -> None:
    await asyncio.sleep(delay)
