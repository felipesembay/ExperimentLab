"""Container-only startup: file secrets, restricted DB roles and trusted proxy IPs."""

import argparse
import ipaddress
import os
import socket
import sys
import time
from pathlib import Path
from urllib.request import urlopen

import psycopg
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from psycopg import sql


def secret(name: str) -> str:
    value = (Path("/run/secrets") / name).read_text().strip()
    if len(value) < 32:
        raise ValueError("Invalid secret file")
    return value


def configure(*, admin: bool = False) -> sa.URL:
    user = "experimentlab_migrator" if admin else "experimentlab_runtime"
    password = secret("db_admin_password" if admin else "db_runtime_password")
    url = sa.URL.create(
        "postgresql+psycopg",
        username=user,
        password=password,
        host="db",
        database=os.environ.get("POSTGRES_DB", "experimentlab"),
    )
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    if not admin:
        os.environ["SESSION_SECRET"] = secret("session_secret")
    return url


def migrate() -> None:
    url = configure(admin=True)
    password = secret("db_runtime_password")
    with psycopg.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False)
    ) as db:
        db.execute(Path("apps/api/sql/bootstrap_roles.sql").read_text())
        row = db.execute(
            "SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls "
            "FROM pg_roles WHERE rolname = 'experimentlab_runtime'"
        ).fetchone()
        if row is not None and any(row):
            raise ValueError("Existing runtime role is privileged")
        memberships = db.execute(
            "SELECT parent.rolname FROM pg_auth_members m "
            "JOIN pg_roles child ON child.oid=m.member JOIN pg_roles parent ON parent.oid=m.roleid "
            "WHERE child.rolname='experimentlab_runtime'"
        ).fetchall()
        if any(role[0] != "experimentlab_app" for role in memberships):
            raise ValueError("Unexpected runtime role membership")
        verb = "CREATE" if row is None else "ALTER"
        db.execute(
            sql.SQL(
                "{} ROLE experimentlab_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                "NOREPLICATION NOBYPASSRLS INHERIT PASSWORD {}"
            ).format(sql.SQL(verb), sql.Literal(password))
        )
        db.execute("GRANT experimentlab_app TO experimentlab_runtime")
    engine = sa.create_engine(url, hide_parameters=True)
    try:
        with engine.begin() as db:
            config = Config("alembic.ini")
            config.attributes["connection"] = db
            command.upgrade(config, "head")
    finally:
        engine.dispose()
    print("Database roles and migrations ready.", flush=True)


def trusted_gateway() -> str:
    deadline = time.monotonic() + 60
    while True:
        try:
            addresses = socket.gethostbyname_ex("gateway")[2]
            if not addresses:
                raise OSError("Gateway address unavailable")
            return ",".join(sorted(str(ipaddress.ip_address(value)) for value in addresses))
        except OSError:
            if time.monotonic() >= deadline:
                raise RuntimeError("Gateway discovery timed out") from None
            time.sleep(0.2)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["migrate", "api", "worker", "check-api"])
    mode = parser.parse_args().mode
    if mode == "migrate":
        migrate()
        return
    url = configure()
    if mode == "check-api":
        engine = sa.create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 3})
        try:
            with engine.connect() as db:
                db.exec_driver_sql("SELECT 1 FROM users LIMIT 0")
            with urlopen("http://127.0.0.1:8000/api/v1/health", timeout=3) as response:
                if response.status != 200:
                    raise RuntimeError("API not ready")
        finally:
            engine.dispose()
        return
    if mode == "worker":
        os.execv(sys.executable, [sys.executable, "-m", "experimentlab_api.worker"])
    gateway = trusted_gateway()
    os.execv(
        sys.executable,
        [
            sys.executable,
            "-m",
            "uvicorn",
            "experimentlab_api.main:create_app",
            "--factory",
            "--host",
            "0.0.0.0",
            "--port",
            "8000",
            "--no-access-log",
            "--proxy-headers",
            "--forwarded-allow-ips",
            gateway,
        ],
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # URLs, SQL literals and credentials must never appear in container logs.
        print(f"Container startup/check failed ({type(error).__name__}).", file=sys.stderr)
        raise SystemExit(1) from None
