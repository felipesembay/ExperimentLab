"""Explicit storage configuration and lazy optional SDK construction."""

from pathlib import Path

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from experimentlab_api.storage.contracts import DEFAULT_MAX_BYTES, ObjectStorage, StorageError
from experimentlab_api.storage.local import LocalObjectStorage


class StorageSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_ignore_empty=True, frozen=True, extra="ignore", hide_input_in_errors=True
    )
    local_root: Path = Field(
        default=Path("data/objects"), validation_alias="EXPERIMENTLAB_OBJECT_DIR"
    )
    max_bytes: int = Field(
        default=DEFAULT_MAX_BYTES,
        ge=1,
        le=1024 * 1024 * 1024,
        validation_alias="EXPERIMENTLAB_STORAGE_MAX_BYTES",
    )
    s3_endpoint_url: str | None = Field(default=None, validation_alias="S3_ENDPOINT_URL")
    s3_bucket: str | None = Field(
        default=None, pattern=r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", validation_alias="S3_BUCKET"
    )
    s3_access_key_id: SecretStr | None = Field(default=None, validation_alias="S3_ACCESS_KEY_ID")
    s3_secret_access_key: SecretStr | None = Field(
        default=None, validation_alias="S3_SECRET_ACCESS_KEY"
    )
    s3_region: str = Field(default="us-east-1", validation_alias="S3_REGION")

    @model_validator(mode="after")
    def complete_s3_config(self) -> "StorageSettings":
        if (
            any((self.s3_endpoint_url, self.s3_access_key_id, self.s3_secret_access_key))
            and not self.s3_bucket
        ):
            raise ValueError("S3 settings require S3_BUCKET; refusing an implicit local fallback")
        if bool(self.s3_access_key_id) != bool(self.s3_secret_access_key):
            raise ValueError("Supply both S3 credential fields or neither")
        if self.s3_endpoint_url is not None:
            from urllib.parse import urlsplit

            parsed = urlsplit(self.s3_endpoint_url)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError(
                    "S3 endpoint must be an HTTP(S) URL without credentials/query/fragment"
                )
        return self


def build_storage(settings: StorageSettings | None = None) -> ObjectStorage:
    config = settings if settings is not None else StorageSettings()
    if config.s3_bucket is None:
        return LocalObjectStorage(config.local_root, max_bytes=config.max_bytes)
    try:
        import boto3
        from botocore.config import Config

        from experimentlab_api.storage.s3 import S3ObjectStorage
    except ImportError:
        raise StorageError("Install experimentlab-api[s3] to use S3 storage") from None
    client = boto3.client(
        "s3",
        endpoint_url=config.s3_endpoint_url,
        region_name=config.s3_region,
        aws_access_key_id=config.s3_access_key_id.get_secret_value()
        if config.s3_access_key_id
        else None,
        aws_secret_access_key=config.s3_secret_access_key.get_secret_value()
        if config.s3_secret_access_key
        else None,
        config=Config(
            signature_version="s3v4",
            connect_timeout=5,
            read_timeout=30,
            retries={"mode": "standard", "max_attempts": 3},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
            s3={"addressing_style": "path"},
        ),
    )
    return S3ObjectStorage(client, config.s3_bucket, max_bytes=config.max_bytes)
