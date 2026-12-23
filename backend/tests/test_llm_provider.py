import pytest

from app.config import resolve_llm_settings


def test_ollama_provider_requires_no_openai_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5:3b")

    settings = resolve_llm_settings()
    assert settings["provider"] == "ollama"
    assert settings["base_url"] == "http://localhost:11434/v1"
    assert settings["model"] == "qwen2.5:3b"
    assert settings["api_key"]


def test_auto_provider_falls_back_to_ollama_without_openai_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "auto")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)

    settings = resolve_llm_settings()
    assert settings["provider"] == "ollama"


def test_auto_provider_prefers_openai_when_key_present(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "auto")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-placeholder-not-real")
    monkeypatch.setenv("LLM_MODEL", "gpt-4.1-mini")

    settings = resolve_llm_settings()
    assert settings["provider"] == "openai"
    assert settings["model"] == "gpt-4.1-mini"


def test_invalid_provider_rejected(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "invalid-provider")
    with pytest.raises(ValueError, match="Unsupported LLM_PROVIDER"):
        resolve_llm_settings()
