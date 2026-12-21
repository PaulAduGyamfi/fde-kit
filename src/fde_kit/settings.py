from pydantic import Field, PositiveFloat
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    llm_provider: str = "anthropic"
    fde_kit_log: str = "./llm_calls.jsonl"
    timeout_s: PositiveFloat = 60.0
    max_attempts: int = Field(default=4, ge=1)
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    openai_base_url: str | None = None


def get_settings() -> Settings:
    return Settings()
