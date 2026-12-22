import json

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

    def fake(url, body, headers):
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
