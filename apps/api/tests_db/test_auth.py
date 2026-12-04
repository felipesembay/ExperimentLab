"""Authentication security with synthetic accounts and real PostgreSQL runtime grants."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from typing import Annotated
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from conftest import migration_config, temporary_database
from fastapi import Depends
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.engine import Engine

from experimentlab_api.auth.http import require_user
from experimentlab_api.auth.service import AuthError, AuthService, token_hash
from experimentlab_api.auth.settings import AuthSettings
from experimentlab_api.db import schema as s
from experimentlab_api.main import create_app
from experimentlab_api.repositories import Actor, Repositories, ResourceNotFoundError
from experimentlab_api.settings import Settings

ORIGIN = "https://synthetic.example.com"
PASSWORD = "synthetic password 123"


@pytest.fixture(scope="module")
def auth_database() -> Iterator[Engine]:
    with temporary_database() as engine:
        with engine.begin() as db:
            command.upgrade(migration_config(db), "head")
        yield engine


@pytest.fixture
def auth(auth_database: Engine) -> Iterator[AuthService]:
    # Use runtime role on every pooled connection, not migration/admin privileges.
    engine = sa.create_engine(
        auth_database.url, connect_args={"options": "-c role=experimentlab_app"}
    )
    settings = AuthSettings(
        secret="synthetic-session-secret-32-characters",
        login_ip_limit=100,
        login_identity_limit=100,
        request_ip_limit=10000,
        request_user_limit=10000,
    )
    with engine.begin() as db:
        db.execute(s.auth_rate_limits.delete())
    yield AuthService(engine, settings)
    engine.dispose()


def client(auth: AuthService) -> TestClient:
    app = create_app(Settings(cors_allowed_origins=(ORIGIN,)), auth=auth)

    @app.get("/api/v1/synthetic/datasets/{dataset_id}")
    def dataset(dataset_id: str, actor: Annotated[Actor, Depends(require_user)]) -> dict:
        from uuid import UUID

        with auth.engine.connect() as db:
            return Repositories(db, actor=actor).datasets.get(UUID(dataset_id))

    return TestClient(app, base_url=ORIGIN)


def bootstrap(c: TestClient) -> dict[str, str]:
    response = c.get("/api/v1/auth/csrf")
    assert response.status_code == 200, response.text
    return {"Origin": ORIGIN, "X-CSRF-Token": response.json()["csrf_token"]}


def account(c: TestClient, *, email: str | None = None) -> tuple[str, dict[str, str]]:
    email = email or f"synthetic-{uuid4().hex}@example.com"
    headers = bootstrap(c)
    response = c.post(
        "/api/v1/auth/register", headers=headers, json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 202, response.text
    response = c.post(
        "/api/v1/auth/login", headers=headers, json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return email, headers


def test_cookie_hash_rotation_restart_and_revocation(auth: AuthService) -> None:
    with client(auth) as c:
        headers = bootstrap(c)
        old = c.cookies.get(auth.settings.cookie_name)
        response = c.get("/api/v1/auth/csrf")
        cookie = response.headers["set-cookie"]
        assert "Secure" in cookie
        assert "HttpOnly" in cookie
        assert "SameSite=lax" in cookie
        assert "Path=/" in cookie
        assert "Domain=" not in cookie
        email, headers = account(c)
        token = c.cookies.get(auth.settings.cookie_name)
        assert token != old
        assert token not in str(c.get("/api/v1/me").json())
        with auth.engine.connect() as db:
            row = db.execute(sa.select(s.users).where(s.users.c.email == email)).mappings().one()
            assert row["password_hash"].startswith("$argon2id$")
            assert auth.hasher.verify(row["password_hash"], PASSWORD)
            assert (
                db.execute(
                    sa.select(s.auth_sessions).where(s.auth_sessions.c.token_hash == token)
                ).first()
                is None
            )
            assert (
                db.execute(
                    sa.select(s.auth_sessions).where(
                        s.auth_sessions.c.token_hash == token_hash(token)
                    )
                ).first()
                is not None
            )
        restarted = AuthService(auth.engine, auth.settings)
        assert restarted.resolve(token).user_id is not None
        assert auth.resolve(old) is None
        assert c.get("/api/v1/me").status_code == 200
        assert c.post("/api/v1/auth/logout", headers=headers).status_code == 204
        assert auth.resolve(token) is None
        assert c.get("/api/v1/me").status_code == 401


@pytest.mark.parametrize("variant", ["missing", "wrong", "origin", "other-session"])
def test_csrf_fail_closed(auth: AuthService, variant: str) -> None:
    with client(auth) as c, client(auth) as other:
        _, headers = account(c)
        if variant == "missing":
            headers.pop("X-CSRF-Token")
        elif variant == "wrong":
            headers["X-CSRF-Token"] = "0" * 64
        elif variant == "origin":
            headers["Origin"] = "https://attacker.example.com"
        else:
            headers["X-CSRF-Token"] = bootstrap(other)["X-CSRF-Token"]
        assert c.post("/api/v1/auth/logout", headers=headers).status_code == 403
        assert c.get("/api/v1/me").status_code == 200


def test_duplicates_credentials_validation_and_no_secrets(
    auth: AuthService, capsys: pytest.CaptureFixture[str]
) -> None:
    with client(auth) as c:
        email, headers = account(c)
        duplicate = c.post(
            "/api/v1/auth/register",
            headers=headers,
            json={"email": email.upper(), "password": "different synthetic password"},
        )
        assert duplicate.status_code == 202
        assert duplicate.json() == {"status": "accepted"}
        wrong = c.post(
            "/api/v1/auth/login",
            headers=headers,
            json={"email": email, "password": "wrong synthetic password"},
        )
        unknown = c.post(
            "/api/v1/auth/login",
            headers=headers,
            json={"email": f"synthetic-{uuid4().hex}@example.com", "password": PASSWORD},
        )
        assert wrong.status_code == unknown.status_code == 401
        assert wrong.json()["detail"] == unknown.json()["detail"]
        bad = c.post(
            "/api/v1/auth/register", headers=headers, json={"email": email, "password": "too short"}
        )
        assert bad.status_code == 422
        assert "too short" not in bad.text
        assert email not in bad.text
        assert c.get("/api/v1/me").headers["cache-control"] == "no-store"
    output = capsys.readouterr().out
    assert PASSWORD not in output
    assert email not in output


@pytest.mark.parametrize("kind", ["absolute", "idle", "deleted-user"])
def test_expiry_and_deleted_account(auth: AuthService, kind: str) -> None:
    with client(auth) as c:
        email, _ = account(c)
        token = c.cookies.get(auth.settings.cookie_name)
        with auth.engine.begin() as db:
            if kind == "deleted-user":
                db.execute(
                    s.users.update()
                    .where(s.users.c.email == email)
                    .values(deleted_at=sa.func.now())
                )
            else:
                values = {"idle_expires_at": sa.func.now() - timedelta(seconds=1)}
                if kind == "absolute":
                    values.update(
                        created_at=sa.func.now() - timedelta(days=2),
                        expires_at=sa.func.now() - timedelta(seconds=1),
                    )
                db.execute(
                    s.auth_sessions.update()
                    .where(s.auth_sessions.c.token_hash == token_hash(token))
                    .values(**values)
                )
        assert c.get("/api/v1/me").status_code == 401


def test_logout_all_preserves_other_users(auth: AuthService) -> None:
    with client(auth) as first, client(auth) as second, client(auth) as stranger:
        email, headers = account(first)
        other_headers = bootstrap(second)
        assert (
            second.post(
                "/api/v1/auth/login",
                headers=other_headers,
                json={"email": email, "password": PASSWORD},
            ).status_code
            == 200
        )
        account(stranger)
        assert first.post("/api/v1/auth/logout-all", headers=headers).status_code == 204
        assert first.get("/api/v1/me").status_code == 401
        assert second.get("/api/v1/me").status_code == 401
        assert stranger.get("/api/v1/me").status_code == 200


def test_http_tenant_actor_is_derived_from_session(auth: AuthService) -> None:
    with client(auth) as owner, client(auth) as stranger:
        _, _ = account(owner)
        owner_id = owner.get("/api/v1/me").json()["user"]["id"]
        from uuid import UUID

        with auth.engine.begin() as db:
            row = Repositories(db, actor=Actor(UUID(owner_id))).datasets.create(
                {"name": "synthetic private", "source": "synthetic", "classification": "synthetic"}
            )
        account(stranger)
        path = f"/api/v1/synthetic/datasets/{row['id']}"
        assert owner.get(path).status_code == 200
        assert stranger.get(path, headers={"X-User-ID": owner_id}).status_code == 404
        assert stranger.get(f"/api/v1/synthetic/datasets/{uuid4()}").status_code == 404


def test_demo_readonly_and_anonymous_http(auth: AuthService) -> None:
    with client(auth) as c:
        assert c.get("/api/v1/auth/session").json()["read_only"]
        response = c.get("/api/v1/auth/demo")
        assert response.status_code == 200
        assert response.json()["read_only"]
        assert "storage_uri" not in response.text
        assert "password_hash" not in response.text
        assert c.post("/api/v1/auth/logout", headers=bootstrap(c)).status_code == 401
        email, _ = account(c)
        with auth.engine.begin() as db:
            owner = db.execute(sa.select(s.users.c.id).where(s.users.c.email == email)).scalar_one()
            rw = Repositories(db, actor=Actor(owner))
            row = rw.datasets.create(
                {"name": "synthetic demo", "source": "synthetic", "classification": "synthetic"}
            )
            ro = Repositories(db, actor=Actor(owner, read_only=True))
            assert ro.datasets.get(row["id"])["name"] == "synthetic demo"
            for repo in (ro.datasets, ro.jobs, ro.experiments):
                with pytest.raises(ResourceNotFoundError):
                    repo.create({})
            with pytest.raises(ResourceNotFoundError):
                ro.datasets.update(row["id"], {"name": "changed"})
            with pytest.raises(ResourceNotFoundError):
                ro.datasets.delete(row["id"])


def test_rate_persistence_atomicity_and_reset(auth: AuthService) -> None:
    key = str(uuid4())

    def request(_: int) -> int:
        try:
            auth.rate("synthetic-concurrency", key, 3)
            return 200
        except AuthError as exc:
            return exc.status

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(request, range(8)))
    assert results.count(200) == 3
    assert results.count(429) == 5
    restarted = AuthService(auth.engine, auth.settings)
    with pytest.raises(AuthError) as error:
        restarted.rate("synthetic-concurrency", key, 3)
    assert error.value.status == 429
    with auth.engine.begin() as db:
        db.execute(
            s.auth_rate_limits.update().values(window_start=sa.func.now() - timedelta(minutes=2))
        )
    restarted.rate("synthetic-concurrency", key, 3)


def test_rate_http_and_proxy_spoofing(auth: AuthService) -> None:
    auth.settings = auth.settings.model_copy(update={"login_ip_limit": 1})
    with client(auth) as c:
        headers = bootstrap(c)
        body = {"email": "synthetic@example.com", "password": PASSWORD}
        assert c.post("/api/v1/auth/login", headers=headers, json=body).status_code == 401
        headers["X-Forwarded-For"] = "192.0.2.4"
        response = c.post("/api/v1/auth/login", headers=headers, json=body)
        assert response.status_code == 429
        assert response.headers["Retry-After"] == "60"


def test_cors_and_stream_body_cap(auth: AuthService) -> None:
    with client(auth) as c:
        response = c.options(
            "/api/v1/auth/login",
            headers={
                "Origin": ORIGIN,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "X-CSRF-Token",
            },
        )
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == ORIGIN
        assert response.headers["access-control-allow-credentials"] == "true"
        headers = bootstrap(c)
        headers["Content-Type"] = "application/json"
        response = c.post("/api/v1/auth/register", headers=headers, content=iter([b" " * 9000]))
        assert response.status_code == 413, response.text
        assert (
            c.options(
                "/api/v1/auth/login",
                headers={
                    "Origin": "https://attacker.example.com",
                    "Access-Control-Request-Method": "POST",
                },
            ).status_code
            == 400
        )


@pytest.mark.parametrize(
    "changes",
    [
        {"secret": "short"},
        {"cookie_secure": False, "environment": "demo"},
        {"idle_seconds": 1000, "lifetime_seconds": 300},
    ],
)
def test_unsafe_settings(changes: dict) -> None:
    with pytest.raises(ValidationError):
        AuthSettings(**{"secret": "synthetic-session-secret-32-characters", **changes})


@pytest.mark.parametrize(
    "origin",
    ["*", "https://*.example.com", "https://example.com/path", "https://user:pass@example.com"],
)
def test_invalid_cors(origin: str) -> None:
    with pytest.raises(ValidationError):
        Settings(cors_allowed_origins=(origin,))


def test_identity_limit_across_peers(auth: AuthService) -> None:
    auth.settings = auth.settings.model_copy(update={"login_identity_limit": 1})
    app = create_app(Settings(cors_allowed_origins=(ORIGIN,)), auth=auth)
    with (
        TestClient(app, base_url=ORIGIN, client=("192.0.2.1", 1000)) as first,
        TestClient(app, base_url=ORIGIN, client=("192.0.2.2", 1000)) as second,
    ):
        email = f"synthetic-{uuid4().hex}@example.com"
        body = {"email": email, "password": PASSWORD}
        assert (
            first.post("/api/v1/auth/login", headers=bootstrap(first), json=body).status_code == 401
        )
        assert (
            second.post("/api/v1/auth/login", headers=bootstrap(second), json=body).status_code
            == 429
        )


@pytest.mark.parametrize("cookie", [None, "", "invalid", "é" * 43, "a" * 43])
def test_invalid_session_tokens(auth: AuthService, cookie: str | None) -> None:
    assert auth.resolve(cookie) is None


def test_rehash_invalid_hash_and_soft_deleted_registration(auth: AuthService) -> None:
    with client(auth) as c:
        email, headers = account(c)
        # Simulate an earlier Argon2id policy; successful verification must upgrade it.
        from argon2 import PasswordHasher

        previous = PasswordHasher(time_cost=2).hash(PASSWORD)
        with auth.engine.begin() as db:
            db.execute(
                s.users.update().where(s.users.c.email == email).values(password_hash=previous)
            )
        response = c.post(
            "/api/v1/auth/login", headers=headers, json={"email": email, "password": PASSWORD}
        )
        assert response.status_code == 200
        headers["X-CSRF-Token"] = response.json()["csrf_token"]
        with auth.engine.begin() as db:
            encoded = db.execute(
                sa.select(s.users.c.password_hash).where(s.users.c.email == email)
            ).scalar_one()
            assert not auth.hasher.check_needs_rehash(encoded)
            db.execute(
                s.users.update()
                .where(s.users.c.email == email)
                .values(password_hash="invalid synthetic hash")
            )
        assert (
            c.post(
                "/api/v1/auth/login", headers=headers, json={"email": email, "password": PASSWORD}
            ).status_code
            == 401
        )
        with auth.engine.begin() as db:
            db.execute(
                s.users.update().where(s.users.c.email == email).values(deleted_at=sa.func.now())
            )
        headers = bootstrap(c)
        assert (
            c.post(
                "/api/v1/auth/register",
                headers=headers,
                json={"email": email, "password": PASSWORD},
            ).status_code
            == 202
        )
        assert (
            c.post(
                "/api/v1/auth/login", headers=headers, json={"email": email, "password": PASSWORD}
            ).status_code
            == 401
        )


def test_session_cap_and_replay(auth: AuthService) -> None:
    with client(auth) as c:
        email, headers = account(c)
        old = c.cookies.get(auth.settings.cookie_name)
        old_csrf = headers["X-CSRF-Token"]
        for _ in range(11):
            response = c.post(
                "/api/v1/auth/login", headers=headers, json={"email": email, "password": PASSWORD}
            )
            assert response.status_code == 200
            headers["X-CSRF-Token"] = response.json()["csrf_token"]
        assert auth.resolve(old) is None
        assert (
            c.post(
                "/api/v1/auth/logout", headers={"Origin": ORIGIN, "X-CSRF-Token": old_csrf}
            ).status_code
            == 403
        )
        user_id = auth.resolve(c.cookies.get(auth.settings.cookie_name)).user_id
        # Generate independent device sessions through the trusted service boundary.
        with auth.engine.begin() as db:
            for _ in range(11):
                auth._issue(db, user_id)
            assert (
                db.execute(
                    sa.select(sa.func.count())
                    .select_from(s.auth_sessions)
                    .where(s.auth_sessions.c.user_id == user_id)
                ).scalar_one()
                == 10
            )


def test_configured_demo_owner_and_queue_write_denial(auth: AuthService) -> None:
    from uuid import UUID

    from experimentlab_api.jobs.queue import PostgresJobQueue

    with client(auth) as c:
        account(c)
        owner = UUID(c.get("/api/v1/me").json()["user"]["id"])
        with auth.engine.begin() as db:
            row = Repositories(db, actor=Actor(owner)).datasets.create(
                {
                    "name": "synthetic curated demo",
                    "source": "synthetic",
                    "classification": "synthetic",
                }
            )
            actor = Actor(owner, read_only=True)
            with pytest.raises(ResourceNotFoundError):
                PostgresJobQueue().enqueue(db, actor=actor, kind="system.ping", payload={})
        auth.settings = auth.settings.model_copy(update={"demo_owner_id": owner})
    with client(auth) as visitor:
        response = visitor.get("/api/v1/auth/demo")
        assert str(row["id"]) in response.text
        assert visitor.get("/api/v1/me").status_code == 401


def test_configuration_absence_and_database_failure(
    auth: AuthService, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SESSION_SECRET", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with TestClient(create_app(), base_url=ORIGIN) as c:
        assert c.get("/api/v1/health").status_code == 200
        assert c.get("/api/v1/auth/csrf").status_code == 503
    from sqlalchemy.exc import OperationalError

    def unavailable(*args: object) -> None:
        raise OperationalError("synthetic", {}, Exception("synthetic password should not leak"))

    monkeypatch.setattr(auth, "rate", unavailable)
    with client(auth) as c:
        response = c.get("/api/v1/auth/session")
        assert response.status_code == 503
        assert "password" not in response.text


def test_populated_auth_migration_and_session_cascade() -> None:
    with temporary_database() as engine, engine.begin() as db:
        config = migration_config(db)
        command.upgrade(config, "0003")
        owner = db.execute(
            s.users.insert()
            .values(email=f"synthetic-{uuid4().hex}@example.com", password_hash="synthetic")
            .returning(s.users.c.id)
        ).scalar_one()
        command.upgrade(config, "head")
        db.execute(
            s.auth_sessions.insert().values(
                token_hash="a" * 64,
                user_id=owner,
                expires_at=sa.func.now() + timedelta(hours=1),
                idle_expires_at=sa.func.now() + timedelta(minutes=10),
            )
        )
        db.execute(s.users.delete().where(s.users.c.id == owner))
        assert db.execute(sa.select(sa.func.count()).select_from(s.auth_sessions)).scalar_one() == 0
        command.downgrade(config, "0003")
        assert "auth_sessions" not in sa.inspect(db).get_table_names()
        assert "auth_rate_limits" not in sa.inspect(db).get_table_names()
        command.upgrade(config, "head")


def test_default_factory_runtime_configuration_and_engine_cleanup(
    auth: AuthService, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SESSION_SECRET", auth.settings.secret.get_secret_value())
    runtime_url = auth.engine.url.update_query_dict({"options": "-c role=experimentlab_app"})
    monkeypatch.setenv("DATABASE_URL", runtime_url.render_as_string(hide_password=False))
    app = create_app(Settings(cors_allowed_origins=(ORIGIN,)))
    disposed = []
    with TestClient(app, base_url=ORIGIN) as c:
        assert app.state.auth_service is None  # No eager DB dependency at startup.
        assert c.get("/api/v1/auth/csrf").status_code == 200
        engine = app.state.auth_service.engine
        with engine.connect() as db:
            assert db.exec_driver_sql("SELECT current_user").scalar_one() == "experimentlab_app"
        sa.event.listen(engine, "engine_disposed", lambda engine: disposed.append(True))
    assert disposed == [True]


def test_factory_respects_app_environment_over_local_env(
    auth: AuthService, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SESSION_SECRET", auth.settings.secret.get_secret_value())
    monkeypatch.setenv("EXPERIMENTLAB_ENV", "local")
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "false")
    with TestClient(create_app(Settings(env="demo")), base_url=ORIGIN) as c:
        assert c.get("/api/v1/auth/csrf").status_code == 503
