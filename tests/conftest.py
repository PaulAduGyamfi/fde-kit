from pathlib import Path

import pytest

from fde_kit.settings import Settings


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        llm_provider="anthropic",
        fde_kit_log=str(tmp_path / "llm_calls.jsonl"),
        anthropic_api_key="test-anth-key",
        openai_api_key="test-oa-key",
    )
