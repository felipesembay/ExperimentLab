"""Build and test an exclusively owned disposable Compose stack (no cloud services)."""

import json
import os
import shutil
import signal
import socket
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

from compose_setup import NAMES, prepare

ROOT = Path(__file__).resolve().parents[1]


def compose_cli() -> list[str]:
    if subprocess.run(["docker", "compose", "version"], capture_output=True).returncode == 0:
        return ["docker", "compose"]
    if shutil.which("docker-compose"):
        return ["docker-compose"]
    raise RuntimeError("Docker Compose v2 is required")


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def main() -> int:
    project = "experimentlab-e2e-" + uuid4().hex[:12]
    artifacts = ROOT / "test-artifacts/compose"
    artifacts.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="experimentlab-compose-") as directory:
        temporary = Path(directory)
        prepare(temporary / "secrets")
        env_file = temporary / "empty.env"
        env_file.touch()
        port = free_port()
        environment = {
            **os.environ,
            "COMPOSE_PROJECT_NAME": project,
            "COMPOSE_SECRETS_DIR": str(temporary / "secrets"),
            "COMPOSE_PORT": str(port),
            "EXPERIMENTLAB_GIT_SHA": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
            ).strip(),
            "PAGES_E2E_BASE_URL": f"http://127.0.0.1:{port}",
            "PAGES_E2E_CHANNEL": os.environ.get("PAGES_E2E_CHANNEL", "chrome"),
            "PAGES_E2E_COMPOSE": "1",
        }
        if subprocess.run(["docker", "buildx", "version"], capture_output=True).returncode:
            environment.update(DOCKER_BUILDKIT="0", COMPOSE_BAKE="false")
        compose = [
            *compose_cli(),
            "--env-file",
            str(env_file),
            "--project-name",
            project,
            "-f",
            str(ROOT / "compose.yaml"),
            "-f",
            str(ROOT / "compose.test.yaml"),
        ]
        environment["PAGES_E2E_COMPOSE_COMMAND_JSON"] = json.dumps(compose)

        def run(arguments: list[str], *, capture: bool = False) -> subprocess.CompletedProcess:
            return subprocess.run(
                arguments,
                cwd=ROOT,
                env=environment,
                check=True,
                text=True,
                capture_output=capture,
            )

        def sql(statement: str) -> str:
            return run(
                [
                    *compose,
                    "exec",
                    "-T",
                    "db",
                    "psql",
                    "-U",
                    "experimentlab_migrator",
                    "-d",
                    "experimentlab",
                    "-tAc",
                    statement,
                ],
                capture=True,
            ).stdout.strip()

        try:
            run([*compose, "config", "--quiet"])
            # Build serially: API/migrate/worker deliberately share exactly one image.
            run([*compose, "build", "api", "web", "gateway"])
            run([*compose, "up", "--detach", "--wait", "--wait-timeout", "180", "--no-build"])
            # Normal startup can run again against persisted data without dropping it.
            run([*compose, "run", "--rm", "migrate"])
            assert (
                sql(
                    "SELECT current_database()='experimentlab' AND NOT rolsuper "
                    "AND NOT rolcreatedb "
                    "AND NOT rolcreaterole AND NOT rolbypassrls AND NOT rolreplication "
                    "AND NOT has_schema_privilege(oid,'public','CREATE') "
                    "AND NOT has_table_privilege(oid,'audit_log','DELETE') "
                    "FROM pg_roles WHERE rolname='experimentlab_runtime'"
                )
                == "t"
            ), "Runtime role must remain restricted"
            # The gateway must replace forged forwarded headers; a genuinely
            # different peer (gateway loopback) must produce a separate IP bucket.
            from urllib.request import Request, urlopen

            sql("DELETE FROM auth_rate_limits")
            for spoofed in ("203.0.113.10", "198.51.100.11"):
                request = Request(
                    environment["PAGES_E2E_BASE_URL"] + "/api/v1/auth/session",
                    headers={"X-Forwarded-For": spoofed, "Forwarded": f"for={spoofed}"},
                )
                with urlopen(request, timeout=10) as response:
                    assert response.status == 200
            assert (
                sql("SELECT string_agg(hits::text,',' ORDER BY hits) FROM auth_rate_limits") == "2"
            )
            run(
                [
                    *compose,
                    "exec",
                    "-T",
                    "gateway",
                    "wget",
                    "-q",
                    "-O",
                    "/dev/null",
                    "http://127.0.0.1:8080/api/v1/auth/session",
                ]
            )
            assert (
                sql("SELECT string_agg(hits::text,',' ORDER BY hits) FROM auth_rate_limits")
                == "1,2"
            )
            print("Runtime privileges and trusted-client-IP forwarding verified.", flush=True)
            specs = sorted((ROOT / "apps/web/e2e").glob("*.spec.ts"))
            for spec in specs:
                # Counters belong only to this temporary UUID-named project.
                sql("DELETE FROM auth_rate_limits")
                run(["pnpm", "--dir", "apps/web", "test:e2e", "--project=pages", spec.name])
            sql("DELETE FROM auth_rate_limits")
            run(["pnpm", "--dir", "apps/web", "test:e2e", "--project=compose"])
            print("Compose E2E passed; removing only the owned test stack.", flush=True)
            return 0
        finally:
            result = subprocess.run(
                [*compose, "logs", "--no-color"],
                cwd=ROOT,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            logs = result.stdout + result.stderr
            for name in NAMES:
                logs = logs.replace(
                    (temporary / "secrets" / name).read_text().strip(), "<redacted>"
                )
            (artifacts / "services.log").write_text(logs)
            subprocess.run(
                [*compose, "down", "--volumes", "--remove-orphans", "--timeout", "20"],
                cwd=ROOT,
                env=environment,
                check=True,
            )


if __name__ == "__main__":

    def shutdown(_signum: int, _frame: object) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, shutdown)
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130) from None
