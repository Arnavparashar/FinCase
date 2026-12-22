"""The LLM gateway: one small interface over a local and a hosted backend.

Select with a spec such as `ollama:qwen2.5:7b` or `anthropic:claude-haiku-5-5`.
"""

import contextlib
import http.client
import json
import os
import socket
import threading
import time
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlsplit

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


class Stopped(Exception):
    """The run was stopped on request."""


class StopSignal:
    """Stops a run from another thread, cutting off a model call that is under way.

    Closing the connection matters: Ollama stops generating when its client goes away.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._socket: socket.socket | None = None
        self._stopped = False

    @property
    def stopped(self) -> bool:
        return self._stopped

    def stop(self) -> None:
        with self._lock:
            self._stopped = True
            if self._socket:
                with contextlib.suppress(OSError):  # already closed
                    self._socket.shutdown(socket.SHUT_RDWR)

    def watch(self, sock: socket.socket | None) -> None:
        """Name the connection to cut, or None when the call is over."""
        with self._lock:
            self._socket = sock
            if sock and self._stopped:
                raise Stopped


def _post(url: str, body: dict, headers: dict, stop: StopSignal | None = None) -> dict:
    """POST JSON. Raises Stopped if stopped, OSError if the backend fails."""
    if stop is None:
        return _exchange(url, body, headers, StopSignal())
    # The call runs in its own thread because cutting a connection does not wake a blocked
    # read on Windows. The caller returns at once; the thread ends when the backend hangs up.
    outcome: dict = {}
    finished = threading.Event()

    def work() -> None:
        try:
            outcome["reply"] = _exchange(url, body, headers, stop)
        except Exception as error:
            outcome["error"] = error
        finally:
            finished.set()

    if not stop.stopped:
        threading.Thread(target=work, daemon=True).start()
        while not finished.wait(0.1) and not stop.stopped:
            pass
    if stop.stopped:
        raise Stopped
    if "error" in outcome:
        raise outcome["error"]
    return outcome["reply"]


def _exchange(url: str, body: dict, headers: dict, stop: StopSignal) -> dict:
    parts = urlsplit(url)
    secure = parts.scheme == "https"
    kind = http.client.HTTPSConnection if secure else http.client.HTTPConnection
    connection = kind(parts.netloc, timeout=300)
    try:
        connection.connect()
        stop.watch(connection.sock)
        connection.request(
            "POST",
            parts.path,
            json.dumps(body).encode(),
            {"Content-Type": "application/json", **headers},
        )
        response = connection.getresponse()
        content = response.read()
        if response.status != 200:
            detail = content[:200].decode(errors="replace")
            raise OSError(f"HTTP {response.status} from {parts.netloc}: {detail}")
        return json.loads(content)
    except http.client.HTTPException as error:
        raise OSError(f"bad reply from {parts.netloc}: {error!r}") from error
    finally:
        stop.watch(None)
        connection.close()


def _as_object(text: str) -> dict | None:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


class OllamaLLM:
    """A local model served by Ollama. Nothing leaves the machine."""

    def __init__(self, model: str, url: str | None = None, stop: StopSignal | None = None):
        url = url or os.environ.get("CASEFILE_OLLAMA_URL", "http://127.0.0.1:11434")
        self.name = model
        self._url = f"{url}/api/chat"
        self._stop = stop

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
            self._stop,
        )
        if "message" not in payload:  # such as {"error": "model not found"}
            raise OSError(f"unexpected reply from Ollama: {str(payload)[:200]}")
        return Reply(
            _as_object(payload["message"]["content"]),
            payload.get("prompt_eval_count", 0) + payload.get("eval_count", 0),
            time.perf_counter() - start,
        )


class AnthropicLLM:
    """A Claude model over the Messages API with structured output."""

    def __init__(
        self,
        model: str,
        api_key: str,
        url: str = "https://api.anthropic.com",
        stop: StopSignal | None = None,
    ):
        if model not in PRICES:
            raise ValueError(f"no price recorded for {model}; add it to PRICES")
        self.name = model
        self._key = api_key
        self._url = f"{url}/v1/messages"
        self._stop = stop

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
            self._stop,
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


def make_llm(spec: str | None = None, stop: StopSignal | None = None) -> LLM:
    spec = spec or os.environ.get("CASEFILE_LLM") or DEFAULT_SPEC
    provider, _, model = spec.partition(":")
    if provider == "ollama" and model:
        return OllamaLLM(model, stop=stop)
    if provider == "anthropic" and model:
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise ValueError("ANTHROPIC_API_KEY is not set")
        return AnthropicLLM(model, key, stop=stop)
    raise ValueError(f"unknown model spec {spec!r}; use ollama:<model> or anthropic:<model>")
