import json
import socket
import threading
import time

import pytest

from casefile.agents import llm as gateway
from casefile.config import load_env


def anthropic_payload(text, stop="end_turn"):
    return {
        "stop_reason": stop,
        "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": text}],
        "usage": {"input_tokens": 1_000_000, "output_tokens": 1_000_000},
    }


def test_hosted_reply_is_parsed_and_costed(monkeypatch):
    sent = {}

    def fake(url, body, headers, stop):
        sent.update(url=url, body=body, headers=headers)
        return anthropic_payload(json.dumps({"ok": True}))

    monkeypatch.setattr(gateway, "_post", fake)
    reply = gateway.AnthropicLLM("claude-haiku-5-5", "k").complete("s", "u", {"type": "object"})
    assert reply.data == {"ok": True}
    assert reply.cost_usd == pytest.approx(0.60)
    assert sent["url"].endswith("/v1/messages")
    assert sent["headers"]["x-api-key"] == "k"
    assert sent["body"]["output_config"]["format"]["type"] == "json_schema"
    assert "temperature" not in sent["body"]


def test_hosted_refusal_is_unusable(monkeypatch):
    monkeypatch.setattr(gateway, "_post", lambda *a: anthropic_payload("{}", "refusal"))
    assert gateway.AnthropicLLM("claude-haiku-5-5", "k").complete("s", "u", {}).data is None


def test_local_reply_is_parsed(monkeypatch):
    monkeypatch.setattr(gateway, "_post", lambda *a: {"message": {"content": "not json"}})
    assert gateway.make_llm("ollama:qwen2.5:7b").complete("s", "u", {}).data is None


def test_model_spec_errors(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    for spec in ("qwen", "other:model", "anthropic:claude-haiku-5-5"):
        with pytest.raises(ValueError):
            gateway.make_llm(spec)


def test_env_file_does_not_override(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text("# c\nCASEFILE_A=1\nCASEFILE_B=2\n")
    monkeypatch.setenv("CASEFILE_B", "kept")
    monkeypatch.delenv("CASEFILE_A", raising=False)
    load_env(path)
    import os

    assert (os.environ["CASEFILE_A"], os.environ["CASEFILE_B"]) == ("1", "kept")
    monkeypatch.delenv("CASEFILE_A")


@pytest.fixture
def silent_backend():
    """Never answers, and keeps its side open after the client leaves (sets `gone`)."""
    listener = socket.create_server(("127.0.0.1", 0))
    received, gone, closed = (threading.Event() for _ in range(3))

    def serve():
        client, _ = listener.accept()
        with client:
            client.settimeout(10)
            while client.recv(65536):
                received.set()
            gone.set()
            closed.wait(10)

    threading.Thread(target=serve, daemon=True).start()
    yield f"http://127.0.0.1:{listener.getsockname()[1]}", received, gone
    closed.set()
    listener.close()


def test_stop_cuts_a_model_call_under_way(silent_backend):
    url, received, gone = silent_backend
    stop, outcome = gateway.StopSignal(), []

    def ask():
        try:
            gateway.OllamaLLM("m", url, stop).complete("s", "u", {})
        except gateway.Stopped:
            outcome.append("stopped")

    thread = threading.Thread(target=ask, daemon=True)
    thread.start()
    assert received.wait(5)
    start = time.perf_counter()
    stop.stop()
    thread.join(5)
    assert outcome == ["stopped"] and time.perf_counter() - start < 2
    assert gone.wait(2)  # the backend sees the client leave, so it stops generating


def test_no_call_is_made_after_a_stop():
    stop = gateway.StopSignal()
    stop.stop()
    with pytest.raises(gateway.Stopped):
        gateway.OllamaLLM("m", "http://127.0.0.1:9", stop).complete("s", "u", {})


def test_an_unreachable_backend_is_an_os_error():
    with socket.create_server(("127.0.0.1", 0)) as listener:
        port = listener.getsockname()[1]
    with pytest.raises(OSError):
        gateway.OllamaLLM("m", f"http://127.0.0.1:{port}").complete("s", "u", {})


def test_an_error_reply_is_an_os_error(monkeypatch):
    monkeypatch.setattr(gateway, "_post", lambda *a: {"error": "model not found"})
    with pytest.raises(OSError, match="model not found"):
        gateway.OllamaLLM("m").complete("s", "u", {})
