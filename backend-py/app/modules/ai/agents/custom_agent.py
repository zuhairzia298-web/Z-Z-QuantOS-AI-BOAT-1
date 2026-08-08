"""Custom Agent Runner.

Loads user-defined agents (``CustomAIAgent`` from the repository) into the
``asyncio.gather`` loop. Two provider types:

  - ``free_local`` : uses the built-in local-fallback provider (no key)
  - ``paid_openai``: uses an OpenAI-compatible client with the agent's
                     decrypted API key (key stored encrypted, never logged)

Each custom agent's ``voting_weight`` (0-20%) is added to the directional
consensus AFTER the core 80% is computed, per the master formula:
``Final = 0.80*core + sum(custom weights)``.
"""
import os

from ....foundation.logger import logger
from ....persistence.repository import decrypt_api_key
from ..clients import (
    OpenAICompatibleClient,
    LocalFallbackClient,
    ManagedProvider,
    LLMError,
    RateLimiter,
    CircuitBreaker,
)
from .base import AgentResult, clamp01


class CustomAgentRunner:
    def __init__(self, agent):
        self.agent = agent
        self.id = f"custom-{agent.get('id')}"
        self.name = agent.get("name") or self.id
        self.weight = float(agent.get("voting_weight") or 0.0)
        self.provider_type = agent.get("provider_type") or "free_local"
        self.model_name = agent.get("model_name") or "default"
        self.system_prompt = agent.get("system_prompt") or ""
        self._provider = None

    def _get_provider(self):
        if self._provider is not None:
            return self._provider
        if self.provider_type == "paid_openai":
            api_key = decrypt_api_key(self.agent.get("api_key_encrypted"))
            base_url = os.environ.get("USER_LLM_BASE_URL", "") or None
            client = OpenAICompatibleClient(
                base_url=base_url or "https://api.openai.com/v1",
                api_key=api_key,
                model=self.model_name,
            )
        else:
            client = LocalFallbackClient()
        self._provider = ManagedProvider(client, retries=1, breaker=CircuitBreaker(failures=3),
                                         limiter=RateLimiter(rpm=20))
        return self._provider

    async def run(self, context=None):
        context = context or {}
        prompt = self.system_prompt or (
            "You are a specialized trading agent. Analyze the given gold market "
            "context and decide direction and confidence. Respond with STRICT JSON "
            '{"direction": "buy"|"sell"|"neutral", "confidence": 0.0..1.0, '
            '"reasoning": "..."}'
        )
        summary = context.get("summary") or context.get("contextSummary") or {}
        user_content = (
            f"Symbol: {context.get('symbol', 'XAUUSD')}\n"
            f"Summary: {summary}\n"
            f"News: {context.get('news') or []}\n"
            "Return strict JSON."
        )
        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": user_content},
        ]
        try:
            provider = self._get_provider()
            result = provider.complete_custom(messages, parser=_custom_parse, temperature=0.1, max_tokens=400)
        except LLMError as exc:
            logger.warn(f"Custom agent {self.name} failed: {exc}")
            return AgentResult(self.id, self.name, self.weight, abstention="PROVIDER_DEGRADED",
                               reasoning=f"Custom agent provider failure: {exc}", data={})
        direction = result["direction"]
        abstention = "TRADE"
        if direction not in ("buy", "sell"):
            abstention = "ABSTAIN" if direction == "neutral" else "DATA_INSUFFICIENT"
        return AgentResult(
            self.id, self.name, self.weight,
            direction=direction,
            confidence=clamp01(result["confidence"]),
            reasoning=result.get("reasoning", ""),
            abstention=abstention,
            data={"providerType": self.provider_type, "model": self.model_name},
        )


def _custom_parse(text, provider_id):
    import json
    import re

    text = (text or "").strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise LLMError(f"{provider_id}: no JSON returned")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise LLMError(f"{provider_id}: invalid JSON: {exc}") from exc
    direction = str(data.get("direction", "neutral")).lower()
    if direction not in ("buy", "sell", "neutral"):
        direction = "neutral"
    return {
        "direction": direction,
        "confidence": clamp01(data.get("confidence", 0.5)),
        "reasoning": str(data.get("reasoning", "")),
    }
