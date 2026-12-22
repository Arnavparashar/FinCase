"""The LLM gateway: one small interface, so backends and test doubles are interchangeable."""

import json
import time
import urllib.request
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Reply:
    data: dict | None  # None when the model did not return a JSON object
    tokens: int
    seconds: float


class LLM(Protocol):
    name: str

    def complete(self, system: str, user: str, schema: dict) -> Reply: ...


class OllamaLLM:
    """A local model served by Ollama. Nothing leaves the machine."""

    def __init__(self, model: str = "qwen2.5:7b", url: str = "http://127.0.0.1:11434"):
        self.name = model
        self._url = f"{url}/api/chat"

    def complete(self, system: str, user: str, schema: dict) -> Reply:
        body = {
            "model": self.name,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "format": schema,
            "stream": False,
            "options": {"temperature": 0, "seed": 0, "num_ctx": 8192, "num_predict": 700},
        }
        request = urllib.request.Request(
            self._url, json.dumps(body).encode(), {"Content-Type": "application/json"}
        )
        start = time.perf_counter()
        with urllib.request.urlopen(request, timeout=300) as response:
            payload = json.load(response)
        try:
            data = json.loads(payload["message"]["content"])
        except json.JSONDecodeError:
            data = None
        return Reply(
            data if isinstance(data, dict) else None,
            payload.get("prompt_eval_count", 0) + payload.get("eval_count", 0),
            time.perf_counter() - start,
        )
