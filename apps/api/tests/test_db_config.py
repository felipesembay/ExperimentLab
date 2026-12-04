"""Database configuration fails explicitly without connecting or exposing credentials."""

import pytest
from pydantic import ValidationError

from experimentlab_api.db.config import DatabaseSettings


def test_database_url_is_explicit_and_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError, match="Field required"):
        DatabaseSettings()
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://synthetic:secret@localhost/synthetic")
    settings = DatabaseSettings()
    assert settings.database_url.get_secret_value().endswith("/synthetic")
    assert "secret" not in repr(settings)


@pytest.mark.parametrize(
    "value",
    [
        "secret",
        "sqlite:///secret",
        "postgresql://secret/db",
        "postgresql+psycopg://synthetic:secret@localhost",
    ],
)
def test_database_url_rejects_wrong_driver_or_missing_database(value: str) -> None:
    with pytest.raises(ValidationError) as error:
        DatabaseSettings(DATABASE_URL=value)
    assert "secret" not in str(error.value)
