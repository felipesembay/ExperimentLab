"""Run explicitly as an operator inside the same frozen image as API/worker."""

import argparse
import json
import time
from pathlib import Path
from uuid import UUID

import sqlalchemy as sa

from experimentlab_api.db.config import DatabaseSettings
from experimentlab_api.repositories import Actor
from experimentlab_api.runs.service import RunService
from experimentlab_api.settings import Settings
from experimentlab_api.storage.settings import build_storage

from .identity import CURATED_OWNER_ID
from .seed import artifacts, enqueue_example, register


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    args = parser.parse_args()
    engine = sa.create_engine(
        DatabaseSettings().database_url.get_secret_value(), hide_parameters=True
    )
    try:
        settings = Settings()
        if not settings.git_sha:
            raise ValueError("The deployed commit is required")
        state = register(engine, build_storage(), artifacts(args.root))
        service = RunService(engine, settings.git_sha)
        runs = []
        for kind in ("quality", "frequentist"):
            row = enqueue_example(engine, settings.git_sha, kind)
            deadline = time.monotonic() + 360
            while row["status"] in {"queued", "running"} and time.monotonic() < deadline:
                time.sleep(2)
                run = service.get(Actor(CURATED_OWNER_ID), UUID(row["run_id"]))
                row["status"] = run.status
            if row["status"] != "succeeded":
                raise ValueError("Curated worker example did not succeed")
            runs.append(row)
        args.state.write_text(json.dumps({**state, "runs": runs}, indent=2) + "\n")
        args.state.chmod(0o600)
        print(
            "Curated catalog/mappings and real worker examples verified; repeat seed is idempotent."
        )
    except Exception as error:
        print(f"Curated seed failed ({type(error).__name__}); no secret details emitted.")
        raise SystemExit(1) from None
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
