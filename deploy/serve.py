"""Two-process public container supervisor; never runs migrations or keeps a host awake."""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import sqlalchemy as sa

from experimentlab_api.auth.settings import AuthSettings
from experimentlab_api.db.config import DatabaseSettings
from experimentlab_api.settings import Settings
from experimentlab_api.storage.settings import StorageSettings


def validate() -> None:
    config = Settings()
    if config.env == "demo":
        auth = AuthSettings(environment="demo")
        if not config.proxy_secret or not auth.cookie_secure:
            raise ValueError("Public demo requires authenticated forwarding and Secure cookies")
        if any(not origin.startswith("https://") for origin in config.cors_allowed_origins):
            raise ValueError("Public demo origins must use HTTPS")
        url = sa.make_url(DatabaseSettings().database_url.get_secret_value())
        if url.query.get("sslmode") != "verify-full":
            raise ValueError("Public PostgreSQL must verify its TLS certificate and hostname")
        storage = StorageSettings()
        if (
            not storage.s3_bucket
            or not storage.s3_endpoint_url
            or not storage.s3_endpoint_url.startswith("https://")
            or not storage.s3_access_key_id
            or not storage.s3_secret_access_key
        ):
            raise ValueError(
                "Public demo requires explicit HTTPS durable object storage credentials"
            )
    else:
        # The same process model can be validated offline with disposable local
        # credentials. This is not a public-demo configuration.
        AuthSettings(environment=config.env)
        DatabaseSettings()
    if (
        not config.git_sha
        or not Path(os.environ.get("EXPERIMENTLAB_LOCK_PATH", "uv.lock")).is_file()
    ):
        raise ValueError("Explicit build and lock provenance are required")
    if int(os.environ.get("EXPERIMENTLAB_WORKER_PER_OWNER_LIMIT", "1")) != 1:
        raise ValueError("Demo worker concurrency must be one per owner")


def main() -> int:
    validate()
    port = int(os.environ.get("PORT", "7860"))
    if not 1024 <= port <= 65535:
        raise ValueError("Invalid container port")
    stopped = False

    def stop(_signum: int, _frame: object) -> None:
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    processes: list[subprocess.Popen] = []
    try:
        processes.append(
            subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "experimentlab_api.main:create_app",
                    "--factory",
                    "--host",
                    "0.0.0.0",
                    "--port",
                    str(port),
                    "--no-access-log",
                    "--no-proxy-headers",
                ],
                start_new_session=True,
            )
        )

        def worker() -> subprocess.Popen:
            # Publication revalidates results in the parent and can load numerical
            # libraries there. Recycle after each claimed job to release that
            # memory before spawning another calculation; idle polling stays warm.
            return subprocess.Popen(
                [sys.executable, "-m", "experimentlab_api.worker", "--max-jobs", "1"],
                start_new_session=True,
            )

        processes.append(worker())
        while not stopped and processes[0].poll() is None:
            result = processes[1].poll()
            if result == 0:
                if not stopped:
                    processes[1] = worker()
            elif result is not None:
                return 1  # Unexpected failure remains visible to the container host.
            time.sleep(0.2)
        return 0 if stopped else 1
    finally:
        for process in processes:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
        for process in processes:
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"Public container configuration failed ({type(error).__name__}).", file=sys.stderr)
        raise SystemExit(1) from None
