"""Runtime settings. Application secrets are never exposed by the API."""

from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    agent_seed_phrase: SecretStr = Field(min_length=32)
    ms_ingest_key: SecretStr | None = None
    web_origins: list[str] = Field(default_factory=list)

    @field_validator("web_origins")
    @classmethod
    def exact_origins(cls, origins: list[str]) -> list[str]:
        for origin in origins:
            parts = urlsplit(origin)
            local = parts.scheme == "http" and parts.hostname in {"localhost", "127.0.0.1"}
            if (
                not origin.isascii()
                or any(char.isspace() for char in origin)
                or "*" in origin
                or "\\" in origin
                or not (parts.scheme == "https" or local)
                or not parts.hostname
                or parts.username is not None
                or parts.password is not None
                or parts.path
                or parts.query
                or parts.fragment
            ):
                raise ValueError("WEB_ORIGINS must contain exact public HTTPS origins")
            _ = parts.port
        return origins
