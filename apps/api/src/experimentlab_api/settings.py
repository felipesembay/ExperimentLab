"""Validated process configuration. Loading a dotenv file is explicit and opt-in."""

from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        populate_by_name=True,
        env_prefix="EXPERIMENTLAB_",
        env_ignore_empty=True,
        frozen=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    env: Literal["local", "dev", "demo"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    git_sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{7,40}$")
    proxy_secret: SecretStr | None = Field(default=None, min_length=32, repr=False)
    demo_max_pending_jobs: int = Field(default=2, ge=1, le=4)
    demo_jobs_per_24h: int = Field(default=20, ge=1, le=100)

    cors_allowed_origins: Annotated[tuple[str, ...], NoDecode] = Field(
        default=("http://localhost:3000", "http://localhost:8000", "http://127.0.0.1:8000"),
        validation_alias="CORS_ALLOWED_ORIGINS",
    )

    @field_validator("cors_allowed_origins", mode="before")
    @classmethod
    def origins(cls, value: object) -> tuple[str, ...]:
        entries = value.split(",") if isinstance(value, str) else value
        if not isinstance(entries, (tuple, list)) or not entries:
            raise ValueError("CORS requires an explicit origin allowlist")
        result = []
        for entry in entries:
            if not isinstance(entry, str):
                raise ValueError("Invalid CORS origin")
            entry = entry.strip().rstrip("/")
            parsed = urlsplit(entry)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or "*" in entry
                or parsed.username
                or parsed.password
                or parsed.path
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError(
                    "CORS entries must be HTTP(S) origins without paths or credentials"
                )
            result.append(entry)
        return tuple(result)
