"""Operator-only smoke for owned synthetic inputs and an actual Render handover.

Credentials are read from Git-ignored files and never printed. Requires the dev
HTTPX dependency; does not create users, alter numerical tolerances or keep a
service awake after the check. --restart explicitly restarts only the supplied
owned demo service. This is a manual deployed check, not the regular pytest gate.
"""

import argparse
import json
import math
import time
from pathlib import Path
from typing import Any

import httpx
import yaml


def check(args: argparse.Namespace) -> None:
    state = json.loads(args.state.read_text())
    expected = json.loads(args.expected.read_text())
    assert state["synthetic"]
    assert state["email"].startswith("synthetic-smoke-")
    assert state["email"].endswith("@example.com")
    assert not state.get("cleaned")
    config = yaml.safe_load(args.render_config.read_text())
    render = httpx.Client(
        base_url="https://api.render.com/v1",
        headers={"Authorization": "Bearer " + config["api"]["key"]},
        timeout=25,
    )
    client = httpx.Client(base_url=args.origin, timeout=30, follow_redirects=False)

    def instance(request_id: str) -> str | None:
        for _ in range(6):
            reply = render.get(
                "/logs",
                params={
                    "ownerId": args.workspace,
                    "resource": args.service,
                    "text": request_id,
                    "direction": "backward",
                    "limit": 5,
                },
            )
            reply.raise_for_status()
            logs = reply.json().get("logs", [])
            if logs:
                return next(
                    (
                        label["value"]
                        for label in logs[-1].get("labels", [])
                        if label["name"] == "instance"
                    ),
                    None,
                )
            time.sleep(2)
        return None

    def ready() -> None:
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            try:
                reply = client.get("/api/v1/health")
                if reply.status_code == 200:
                    return
            except httpx.TransportError:
                pass
            time.sleep(3)
        raise AssertionError("Public API did not become ready")

    def verify() -> tuple[str | None, dict[str, Any]]:
        reply = client.get("/api/v1/runs/" + state["run_id"])
        assert reply.status_code == 200, f"Run read HTTP {reply.status_code}"
        run = reply.json()
        assert run["status"] == "succeeded"
        assert run["classification"] == "synthetic"
        provenance = run["result"]["provenance"]
        for key in ["git_sha", "source_sha256", "lock_hash", "engine_version", "dependencies"]:
            assert provenance[key] == expected[key], f"Provenance mismatch: {key}"
        assert math.isclose(
            run["result"]["comparisons"][0]["result"]["p_value"],
            expected["p_value"],
            rel_tol=1e-10,
            abs_tol=1e-12,
        )
        actual_instance = instance(reply.headers["x-request-id"])
        preview = client.get("/api/v1/dataset-versions/" + state["dataset_version_id"] + "/preview")
        assert preview.status_code == 200
        assert client.get("/api/v1/me").status_code == 200
        return actual_instance, run

    try:
        print("Waiting for public readiness.", flush=True)
        ready()
        print("Bootstrapping the owned synthetic session.", flush=True)
        csrf = client.get("/api/v1/auth/csrf")
        csrf.raise_for_status()
        login = client.post(
            "/api/v1/auth/login",
            headers={
                "Origin": args.origin,
                "X-CSRF-Token": csrf.json()["csrf_token"],
            },
            json={"email": state["email"], "password": state["password"]},
        )
        assert login.status_code == 200, f"Login HTTP {login.status_code}"
        cookie = next(c for c in client.cookies.jar if c.name == "__Host-experimentlab_session")
        assert cookie.secure
        assert cookie.has_nonstandard_attr("HttpOnly")
        print("Verifying the pre-restart result and tracing its instance.", flush=True)
        before, _ = verify()
        assert before, "Pre-restart instance could not be identified"
        print("Pre-restart session/result/S3/fingerprints/engine agreement passed.", flush=True)
        if args.restart:
            reply = render.post("/services/" + args.service + "/restart")
            assert reply.status_code == 200
            deadline = time.monotonic() + 360
            while time.monotonic() < deadline:
                try:
                    after, run = verify()
                    if after and after != before:
                        evidence = {
                            "synthetic": True,
                            "before": before,
                            "after": after,
                            "public_request_verified_on_new_instance": True,
                            "run_status": run["status"],
                            "git_sha": expected["git_sha"],
                        }
                        args.evidence.write_text(json.dumps(evidence, indent=2) + "\n")
                        args.evidence.chmod(0o600)
                        print(json.dumps(evidence), flush=True)
                        break
                except (httpx.TransportError, AssertionError):
                    # A rolling restart can temporarily return 502/503; the deadline
                    # remains bounded and the final successful request must trace
                    # to a different API instance, not merely a new worker log.
                    pass
                time.sleep(10)
            else:
                raise AssertionError("No proven post-handover public read within deadline")
    finally:
        client.close()
        render.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--service", required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--expected", type=Path, required=True)
    parser.add_argument("--render-config", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--restart", action="store_true")
    args = parser.parse_args()
    if not args.origin.startswith("https://"):
        parser.error("Public smoke requires HTTPS")
    try:
        check(args)
    except Exception as error:
        # HTTPX errors can contain URLs. Never emit provider request headers or
        # credential-bearing exception text from this operator helper.
        print(f"Deployed smoke failed ({type(error).__name__}).")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
