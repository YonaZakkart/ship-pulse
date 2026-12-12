"""Runtime settings. Application secrets are never exposed by the API."""

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    agent_seed_phrase: SecretStr = Field(min_length=32)
    ms_ingest_key: SecretStr | None = None
