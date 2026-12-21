import pytest
from pydantic import ValidationError

from fde_kit.settings import Settings, get_settings


def test_settings_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("LLM_PROVIDER", "FDE_KIT_LOG", "TIMEOUT_S", "MAX_ATTEMPTS"):
        monkeypatch.delenv(var, raising=False)

    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.llm_provider == "anthropic"
    assert s.fde_kit_log == "./llm_calls.jsonl"
    assert s.timeout_s == 60.0
    assert s.max_attempts == 4


def test_get_settings_reads_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("FDE_KIT_LOG", "/tmp/custom.jsonl")

    s = get_settings()
    assert s.llm_provider == "openai"
    assert s.fde_kit_log == "/tmp/custom.jsonl"


def test_settings_validation_rejects_invalid_values() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, timeout_s=0)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        Settings(_env_file=None, max_attempts=0)  # type: ignore[call-arg]
