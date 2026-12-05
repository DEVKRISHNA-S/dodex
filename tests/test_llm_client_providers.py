import pytest

from patchpilot.llm_client import LLMClient


def test_groq_provider_requires_api_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("GROQ_MODEL", "some-model")

    with pytest.raises(ValueError, match="API key"):
        LLMClient(provider="groq")


def test_groq_provider_works_with_explicit_args():
    client = LLMClient(provider="groq", model="some-model", api_key="fake-key")

    assert client.provider == "groq"
    assert client.model == "some-model"
    assert client.client.base_url.host == "api.groq.com"


def test_ollama_provider_does_not_require_api_key():
    client = LLMClient(provider="ollama", model="llama3")

    assert client.provider == "ollama"
    assert client.model == "llama3"
    assert "11434" in str(client.client.base_url)


def test_ollama_custom_base_url():
    client = LLMClient(
        provider="ollama", model="llama3", base_url="http://192.168.1.50:11434/v1"
    )

    assert "192.168.1.50" in str(client.client.base_url)


def test_openai_provider_requires_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with pytest.raises(ValueError, match="API key"):
        LLMClient(provider="openai", model="gpt-4o-mini")


def test_unknown_provider_rejected():
    with pytest.raises(ValueError, match="Unknown provider"):
        LLMClient(provider="made_up_provider", model="x")


def test_anthropic_raises_not_implemented():
    with pytest.raises(NotImplementedError):
        LLMClient(provider="anthropic", model="claude-3")


def test_missing_model_raises_clear_error(monkeypatch):
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    with pytest.raises(ValueError, match="model"):
        LLMClient(provider="groq", api_key="fake-key")