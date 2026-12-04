"""Safe session defaults; configuration is explicit and never logged."""

from typing import Literal
from uuid import UUID

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthSettings(BaseSettings):
    model_config = SettingsConfigDict(
        populate_by_name=True,
        frozen=True,
        extra="ignore",
        env_ignore_empty=True,
        hide_input_in_errors=True,
    )
    secret: SecretStr = Field(validation_alias="SESSION_SECRET", min_length=32)
    environment: Literal["local", "dev", "demo"] = Field(
        default="local", validation_alias="EXPERIMENTLAB_ENV"
    )
    cookie_secure: bool = Field(default=True, validation_alias="SESSION_COOKIE_SECURE")
    lifetime_seconds: int = Field(
        default=86400, ge=300, le=604800, validation_alias="SESSION_LIFETIME_SECONDS"
    )
    idle_seconds: int = Field(
        default=1800, ge=60, le=86400, validation_alias="SESSION_IDLE_SECONDS"
    )
    login_ip_limit: int = Field(default=10, ge=1, le=100, validation_alias="AUTH_LOGIN_IP_LIMIT")
    login_identity_limit: int = Field(
        default=5, ge=1, le=100, validation_alias="AUTH_LOGIN_IDENTITY_LIMIT"
    )
    request_ip_limit: int = Field(
        default=120, ge=1, le=10000, validation_alias="AUTH_REQUEST_IP_LIMIT"
    )
    request_user_limit: int = Field(
        default=300, ge=1, le=10000, validation_alias="AUTH_REQUEST_USER_LIMIT"
    )
    demo_owner_id: UUID | None = Field(default=None, validation_alias="DEMO_WORKSPACE_OWNER_ID")

    @model_validator(mode="after")
    def safe_session(self) -> "AuthSettings":
        if not self.cookie_secure and self.environment != "local":
            raise ValueError("Insecure session cookies are only allowed in local mode")
        if self.idle_seconds > self.lifetime_seconds:
            raise ValueError("Session idle timeout must not exceed absolute lifetime")
        return self

    @property
    def cookie_name(self) -> str:
        return "__Host-experimentlab_session" if self.cookie_secure else "experimentlab_session"
