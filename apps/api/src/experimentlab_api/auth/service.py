"""Narrow trusted credential/session boundary, separate from actor-scoped CRUD."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from threading import BoundedSemaphore
from uuid import UUID

import sqlalchemy as sa
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection, Engine

from experimentlab_api.auth.settings import AuthSettings
from experimentlab_api.db import schema as s


class AuthError(Exception):
    def __init__(self, status: int) -> None:
        self.status = status
        super().__init__("Authentication request could not be completed")


@dataclass(frozen=True)
class Session:
    token_hash: str
    user_id: UUID | None
    expires_at: datetime


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


class AuthService:
    def __init__(self, engine: Engine, settings: AuthSettings) -> None:
        self.engine = engine
        self.settings = settings
        self.hasher = PasswordHasher()  # RFC 9106 low-memory Argon2id defaults.
        self._password_slots = BoundedSemaphore(2)
        self._dummy = self.hasher.hash(secrets.token_urlsafe(32))

    def _mac(self, namespace: str, value: str) -> str:
        return hmac.new(
            self.settings.secret.get_secret_value().encode(),
            f"{namespace}:{value}".encode(),
            hashlib.sha256,
        ).hexdigest()

    def csrf(self, cookie: str) -> str:
        return self._mac("csrf", cookie)

    def rate(self, namespace: str, value: str, limit: int) -> None:
        """Persist counts independently of failed auth/CSRF/business transactions."""
        key = self._mac(f"rate:{namespace}", value)
        now = sa.func.clock_timestamp()
        reset = s.auth_rate_limits.c.window_start <= now - timedelta(seconds=60)
        with self.engine.begin() as db:
            statement = insert(s.auth_rate_limits).values(key=key, hits=1, window_start=now)
            hits = db.execute(
                statement.on_conflict_do_update(
                    index_elements=[s.auth_rate_limits.c.key],
                    set_={
                        "hits": sa.case((reset, 1), else_=s.auth_rate_limits.c.hits + 1),
                        "window_start": sa.case(
                            (reset, now), else_=s.auth_rate_limits.c.window_start
                        ),
                    },
                ).returning(s.auth_rate_limits.c.hits)
            ).scalar_one()
            expired = (
                sa.select(s.auth_rate_limits.c.key)
                .where(s.auth_rate_limits.c.window_start < now - timedelta(days=1))
                .limit(100)
            )
            db.execute(s.auth_rate_limits.delete().where(s.auth_rate_limits.c.key.in_(expired)))
        if hits > limit:
            raise AuthError(429)

    def _resolve(self, db: Connection, cookie: str | None, *, lock: bool = False) -> Session | None:
        if cookie is None or re.fullmatch(r"[A-Za-z0-9_-]{43}", cookie) is None:
            return None
        now = sa.func.clock_timestamp()
        live_user = s.auth_sessions.c.user_id.in_(
            sa.select(s.users.c.id).where(s.users.c.deleted_at.is_(None))
        )
        statement = sa.select(s.auth_sessions).where(
            s.auth_sessions.c.token_hash == token_hash(cookie),
            s.auth_sessions.c.expires_at > now,
            s.auth_sessions.c.idle_expires_at > now,
            sa.or_(s.auth_sessions.c.user_id.is_(None), live_user),
        )
        if lock:
            statement = statement.with_for_update()
        row = db.execute(statement).mappings().one_or_none()
        if row is None:
            return None
        return Session(row["token_hash"], row["user_id"], row["expires_at"])

    def resolve(self, cookie: str | None) -> Session | None:
        with self.engine.begin() as db:
            session = self._resolve(db, cookie, lock=True)
            if session is not None:
                idle = self.settings.idle_seconds if session.user_id else 600
                db.execute(
                    s.auth_sessions.update()
                    .where(s.auth_sessions.c.token_hash == session.token_hash)
                    .values(
                        last_seen_at=sa.func.clock_timestamp(),
                        idle_expires_at=sa.func.least(
                            session.expires_at, sa.func.clock_timestamp() + timedelta(seconds=idle)
                        ),
                    )
                )
            return session

    def require_csrf(self, db: Connection, cookie: str | None, csrf: str | None) -> Session:
        session = self._resolve(db, cookie, lock=True)
        if (
            session is None
            or cookie is None
            or csrf is None
            or re.fullmatch(r"[0-9a-f]{64}", csrf) is None
            or not hmac.compare_digest(self.csrf(cookie), csrf)
        ):
            raise AuthError(403)
        return session

    def _issue(self, db: Connection, user_id: UUID | None) -> str:
        cookie = secrets.token_urlsafe(32)
        now = sa.func.now()  # One DB timestamp for equal pre-auth absolute/idle deadlines.
        lifetime = self.settings.lifetime_seconds if user_id else 600
        idle = min(lifetime, self.settings.idle_seconds) if user_id else 600
        db.execute(
            s.auth_sessions.insert().values(
                token_hash=token_hash(cookie),
                user_id=user_id,
                expires_at=now + timedelta(seconds=lifetime),
                idle_expires_at=now + timedelta(seconds=idle),
            )
        )
        expired = (
            sa.select(s.auth_sessions.c.token_hash)
            .where(
                sa.or_(
                    s.auth_sessions.c.expires_at <= now, s.auth_sessions.c.idle_expires_at <= now
                )
            )
            .limit(100)
        )
        db.execute(s.auth_sessions.delete().where(s.auth_sessions.c.token_hash.in_(expired)))
        if user_id:
            older = sa.select(s.auth_sessions.c.token_hash).where(
                s.auth_sessions.c.user_id == user_id,
                s.auth_sessions.c.token_hash != token_hash(cookie),
            )
            older = older.order_by(
                s.auth_sessions.c.last_seen_at.desc(), s.auth_sessions.c.token_hash
            ).offset(9)
            db.execute(s.auth_sessions.delete().where(s.auth_sessions.c.token_hash.in_(older)))
        return cookie

    def bootstrap(self, cookie: str | None) -> tuple[str, str]:
        with self.engine.begin() as db:
            session = self._resolve(db, cookie)
            if session is None or cookie is None:
                cookie = self._issue(db, None)
        return cookie, self.csrf(cookie)

    def register(
        self, cookie: str | None, csrf: str | None, email: str, password: str, locale: str
    ) -> None:
        with self._password_slots:
            encoded = self.hasher.hash(password)
        with self.engine.begin() as db:
            self.require_csrf(db, cookie, csrf)
            # Identical public response for new, existing and soft-deleted addresses.
            db.execute(
                insert(s.users)
                .values(email=email, password_hash=encoded, locale=locale)
                .on_conflict_do_nothing(index_elements=[s.users.c.email])
            )

    def login(self, cookie: str | None, csrf: str | None, email: str, password: str) -> str:
        with self.engine.begin() as db:
            previous = self.require_csrf(db, cookie, csrf)
            row = (
                db.execute(
                    sa.select(s.users.c.id, s.users.c.password_hash)
                    .where(s.users.c.email == email, s.users.c.deleted_at.is_(None))
                    .with_for_update()
                )
                .mappings()
                .one_or_none()
            )
            try:
                with self._password_slots:
                    self.hasher.verify(row["password_hash"] if row else self._dummy, password)
            except (VerificationError, InvalidHashError):
                raise AuthError(401) from None
            if row is None:
                raise AuthError(401)
            if self.hasher.check_needs_rehash(row["password_hash"]):
                with self._password_slots:
                    encoded = self.hasher.hash(password)
                db.execute(
                    s.users.update().where(s.users.c.id == row["id"]).values(password_hash=encoded)
                )
            db.execute(
                s.auth_sessions.delete().where(s.auth_sessions.c.token_hash == previous.token_hash)
            )
            return self._issue(db, row["id"])

    def logout(self, cookie: str | None, csrf: str | None, *, all_sessions: bool = False) -> None:
        with self.engine.begin() as db:
            session = self.require_csrf(db, cookie, csrf)
            if all_sessions and session.user_id is None:
                raise AuthError(401)
            predicate = (
                (s.auth_sessions.c.user_id == session.user_id)
                if all_sessions
                else (s.auth_sessions.c.token_hash == session.token_hash)
            )
            db.execute(s.auth_sessions.delete().where(predicate))
