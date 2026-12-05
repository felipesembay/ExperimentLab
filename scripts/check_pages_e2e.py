"""Run product-page E2E against isolated synthetic data and disposable local services.

Requires Docker, Node22, pnpm and Chrome (or PAGES_E2E_CHANNEL=chromium after
`pnpm --dir apps/web exec playwright install chromium`). No persistent volumes,
existing database or real account is accessed. No services remain after exit.
"""

import argparse
import os
import secrets
import signal
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen
from uuid import uuid4

import sqlalchemy as sa
from alembic import command
from alembic.config import Config

ROOT = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def ready(url: str, process: subprocess.Popen[bytes]) -> None:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("A test server exited; inspect the service log")
        try:
            with urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except (OSError, URLError):
            time.sleep(0.2)
    raise RuntimeError("Test server did not become ready")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--preview",
        action="store_true",
        help="Keep disposable preview services alive until interrupted",
    )
    args = parser.parse_args()
    container = f"experimentlab-pages-{uuid4().hex[:12]}"
    processes: list[subprocess.Popen[bytes]] = []
    created = False
    with tempfile.TemporaryDirectory(prefix="experimentlab-pages-") as directory:
        logs = Path(directory)
        engine = None
        try:
            subprocess.run(
                [
                    "docker",
                    "run",
                    "--detach",
                    "--rm",
                    "--name",
                    container,
                    "--publish",
                    "127.0.0.1::5432",
                    "--env",
                    "POSTGRES_USER=synthetic_migrator",
                    "--env",
                    "POSTGRES_PASSWORD=synthetic-local-only",
                    "--env",
                    "POSTGRES_DB=synthetic_pages",
                    "postgres:16",
                ],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            created = True
            port = (
                subprocess.check_output(["docker", "port", container, "5432"], text=True)
                .strip()
                .rsplit(":", 1)[1]
            )
            engine = sa.create_engine(
                f"postgresql+psycopg://synthetic_migrator:synthetic-local-only@127.0.0.1:{port}/synthetic_pages",
                hide_parameters=True,
            )
            for attempt in range(60):
                try:
                    with engine.connect():
                        break
                except sa.exc.OperationalError:
                    if attempt == 59:
                        raise
                    time.sleep(0.2)
            with engine.begin() as db:
                db.exec_driver_sql((ROOT / "apps/api/sql/bootstrap_roles.sql").read_text())
                config = Config(str(ROOT / "alembic.ini"))
                config.attributes["connection"] = db
                command.upgrade(config, "head")
            api_port, web_port = free_port(), free_port()
            api_url, web_url = f"http://127.0.0.1:{api_port}", f"http://127.0.0.1:{web_port}"
            environment = {
                **os.environ,
                "DATABASE_URL": engine.url.update_query_dict(
                    {"options": "-c role=experimentlab_app"}
                ).render_as_string(hide_password=False),
                "SESSION_SECRET": secrets.token_urlsafe(48),
                "EXPERIMENTLAB_GIT_SHA": subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
                ).strip(),
                "EXPERIMENTLAB_LOCK_PATH": str(ROOT / "uv.lock"),
                "SESSION_COOKIE_SECURE": "false",
                "EXPERIMENTLAB_ENV": "local",
                "CORS_ALLOWED_ORIGINS": web_url,
                "EXPERIMENTLAB_OBJECT_DIR": str(logs / "objects"),
                "AUTH_REQUEST_IP_LIMIT": "10000",
                "AUTH_REQUEST_USER_LIMIT": "10000",
                "AUTH_LOGIN_IP_LIMIT": "100",
                "AUTH_LOGIN_IDENTITY_LIMIT": "100",
                "EXPERIMENTLAB_API_ORIGIN": api_url,
                "NEXT_TELEMETRY_DISABLED": "1",
                "PAGES_E2E_BASE_URL": web_url,
                "PAGES_E2E_CHANNEL": os.environ.get("PAGES_E2E_CHANNEL", "chrome"),
            }
            subprocess.run(
                ["pnpm", "--dir", "apps/web", "build"], cwd=ROOT, env=environment, check=True
            )
            with (logs / "api.log").open("wb") as api_log, (logs / "web.log").open("wb") as web_log:
                api = subprocess.Popen(
                    [
                        str(ROOT / ".venv/bin/python"),
                        "-m",
                        "uvicorn",
                        "experimentlab_api.main:create_app",
                        "--factory",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(api_port),
                        "--no-access-log",
                    ],
                    cwd=ROOT,
                    env=environment,
                    stdout=api_log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                processes.append(api)
                worker_log = (logs / "worker.log").open("wb")
                try:
                    worker = subprocess.Popen(
                        [str(ROOT / ".venv/bin/python"), "-m", "experimentlab_api.worker"],
                        cwd=ROOT,
                        env=environment,
                        stdout=worker_log,
                        stderr=subprocess.STDOUT,
                        start_new_session=True,
                    )
                    processes.append(worker)
                finally:
                    worker_log.close()
                web = subprocess.Popen(
                    [
                        "node",
                        "node_modules/next/dist/bin/next",
                        "start",
                        "--hostname",
                        "127.0.0.1",
                        "--port",
                        str(web_port),
                    ],
                    cwd=ROOT / "apps/web",
                    env=environment,
                    stdout=web_log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                processes.append(web)
                ready(api_url + "/api/v1/health", api)
                ready(web_url + "/en", web)
                if args.preview:
                    print(
                        f"Preview: {web_url}/pt-BR (disposable local data; Ctrl+C stops services)",
                        flush=True,
                    )
                    while api.poll() is None and web.poll() is None:
                        time.sleep(1)
                    raise RuntimeError("A preview service stopped unexpectedly")
                for spec in sorted((ROOT / "apps/web/e2e").glob("*.spec.ts")):
                    # Each spec has independent auth-limit state in this exclusively
                    # owned disposable database; production limits stay unchanged.
                    with engine.begin() as db:
                        db.exec_driver_sql("DELETE FROM auth_rate_limits")
                    result = subprocess.run(
                        ["pnpm", "--dir", "apps/web", "test:e2e", spec.name],
                        cwd=ROOT,
                        env=environment,
                        check=False,
                    )
                    if result.returncode:
                        return result.returncode
                return 0
        finally:
            for process in reversed(processes):
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait()
            if engine is not None:
                engine.dispose()
            if created:
                subprocess.run(["docker", "stop", container], check=True, stdout=subprocess.DEVNULL)


def shutdown(_signum: int, _frame: object) -> None:
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, shutdown)
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130) from None
