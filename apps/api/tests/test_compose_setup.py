"""Local container secret/setup safeguards; no Docker or external services here."""

import os
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
PREPARE = runpy.run_path(str(ROOT / "scripts/compose_setup.py"))["prepare"]
RUNTIME = runpy.run_path(str(ROOT / "docker/runtime.py"))


def test_secrets_are_generated_once_under_a_private_directory(tmp_path: Path) -> None:
    directory = tmp_path / "owned"
    PREPARE(directory)
    before = {p.name: p.read_text() for p in directory.iterdir()}
    assert set(before) == {"db_admin_password", "db_runtime_password", "session_secret"}
    assert len(set(before.values())) == 3
    assert all(len(value.strip()) >= 32 for value in before.values())
    PREPARE(directory)
    assert before == {p.name: p.read_text() for p in directory.iterdir()}
    assert directory.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o444 for p in directory.iterdir())


def test_secret_setup_rejects_symbolic_links(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "link"
    link.symlink_to(target, target_is_directory=True)
    with pytest.raises(ValueError, match="symbolic link"):
        PREPARE(link)
    directory = tmp_path / "owned"
    directory.mkdir()
    (directory / "db_admin_password").symlink_to(target / "not-a-secret")
    with pytest.raises(ValueError, match="invalid"):
        PREPARE(directory)


def test_existing_invalid_secrets_are_never_silently_replaced(tmp_path: Path) -> None:
    (tmp_path / "db_admin_password").write_text("synthetic short value")
    with pytest.raises(ValueError, match="invalid"):
        PREPARE(tmp_path)
    assert (tmp_path / "db_admin_password").read_text() == "synthetic short value"


@pytest.mark.parametrize("admin", [False, True])
def test_container_credentials_are_separate_and_passwords_url_escaped(
    monkeypatch: pytest.MonkeyPatch, admin: bool
) -> None:
    configure = RUNTIME["configure"]
    requested: list[str] = []

    def synthetic_secret(name: str) -> str:
        requested.append(name)
        return "synthetic:/?@%secret-" * 3

    monkeypatch.setitem(configure.__globals__, "secret", synthetic_secret)
    monkeypatch.setenv("DATABASE_URL", "synthetic prior value")
    monkeypatch.setenv("SESSION_SECRET", "synthetic prior secret")
    url = configure(admin=admin)
    assert url.username == ("experimentlab_migrator" if admin else "experimentlab_runtime")
    assert url.password == "synthetic:/?@%secret-" * 3
    assert os.environ["DATABASE_URL"] == url.render_as_string(hide_password=False)
    assert requested == (
        ["db_admin_password"] if admin else ["db_runtime_password", "session_secret"]
    )
    if admin:
        assert os.environ["SESSION_SECRET"] == "synthetic prior secret"


def test_trusted_gateway_uses_only_resolved_peer_addresses(monkeypatch: pytest.MonkeyPatch) -> None:
    gateway = RUNTIME["trusted_gateway"]
    monkeypatch.setattr(
        gateway.__globals__["socket"],
        "gethostbyname_ex",
        lambda hostname: (hostname, [], ["172.30.0.3", "172.30.0.2"]),
    )
    assert gateway() == "172.30.0.2,172.30.0.3"
    assert "*" not in gateway()
