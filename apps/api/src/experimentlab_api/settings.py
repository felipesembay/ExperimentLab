"""Validated process configuration. Loading a dotenv file is explicit and opt-in."""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="EXPERIMENTLAB_", env_ignore_empty=True, frozen=True, extra="ignore"
    )

    env: Literal["local", "dev", "demo"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    git_sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{7,40}$")
