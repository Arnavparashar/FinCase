"""The LLM gateway: one small interface over a local and a hosted backend.

Select with a spec such as `ollama:qwen2.5:7b` or `anthropic:claude-haiku-5-5`.
"""

import json
import os
import time
import urllib.request
from dataclasses import dataclass
from typing import Protocol

DEFAULT_SPEC = "ollama:qwen2.5:7b"
# USD per million tokens (input, output), for prompts up to 100k tokens. Checked against
# the model's documentation page on 2026-12-22; update if pricing changes.
PRICES = {"claude-haiku-5-5": (0.10, 0.50)}


@dataclass(frozen=True)
class Reply:
    data: dict | None  # None when the model did not return a usable JSON object
    tokens: int
    seconds: float
    cost_usd: float = 0.0


class LLM(Protocol):
    name: str

    def complete(self, system: str, user: str, schema: dict) -> Reply: ...


def _post(url: str, body: dict, headers: dict) -> dict:
    request = urllib.request.Request(
        url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers}
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)


def _as_object(text: str) -> dict | None:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


class OllamaLLM:
    """A local model served by Ollama. Nothing leaves the machine."""

    def __init__(self, model: str, url: str | None = None):
        url = url or os.environ.get("CASEFILE_OLLAMA_URL", "http://127.0.0.1:11434")
        self.name = model
        self._url = f"{url}/api/chat"

    def complete(self, system: str, user: str, schema: dict) -> Reply:
        start = time.perf_counter()
        payload = _post(
            self._url,
            {
                "model": self.name,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "format": schema,
                "stream": False,
                "options": {"temperature": 0, "seed": 0, "num_ctx": 8192, "num_predict": 700},
            },
            {},
        )
        return Reply(
            _as_object(payload["message"]["content"]),
            payload.get("prompt_eval_count", 0) + payload.get("eval_count", 0),
            time.perf_counter() - start,
        )


class AnthropicLLM:
    """A Claude model over the Messages API with structured output."""

    def __init__(self, model: str, api_key: str, url: str = "https://api.anthropic.com"):
        if model not in PRICES:
            raise ValueError(f"no price recorded for {model}; add it to PRICES")
        self.name = model
        self._key = api_key
        self._url = f"{url}/v1/messages"

    def complete(self, system: str, user: str, schema: dict) -> Reply:
        start = time.perf_counter()
        payload = _post(
            self._url,
            {
                "model": self.name,
                "max_tokens": 4000,
                "system": system,
                "messages": [{"role": "user", "content": user}],
                "output_config": {
                    "effort": "low",
                    "format": {"type": "json_schema", "schema": schema},
                },
            },
            {"x-api-key": self._key, "anthropic-version": "2026-10-21"},
        )
        usage = payload.get("usage", {})
        sent, received = usage.get("input_tokens", 0), usage.get("output_tokens", 0)
        price_in, price_out = PRICES[self.name]
        # A refusal or a cut-off reply is treated like invalid output.
        usable = payload.get("stop_reason") == "end_turn"
        text = "".join(b["text"] for b in payload.get("content", []) if b.get("type") == "text")
        return Reply(
            _as_object(text) if usable else None,
            sent + received,
            time.perf_counter() - start,
            (sent * price_in + received * price_out) / 1_000_000,
        )


def make_llm(spec: str | None = None) -> LLM:
    spec = spec or os.environ.get("CASEFILE_LLM") or DEFAULT_SPEC
    provider, _, model = spec.partition(":")
    if provider == "ollama" and model:
        return OllamaLLM(model)
    if provider == "anthropic" and model:
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise ValueError("ANTHROPIC_API_KEY is not set")
        return AnthropicLLM(model, key)
    raise ValueError(f"unknown model spec {spec!r}; use ollama:<model> or anthropic:<model>")
