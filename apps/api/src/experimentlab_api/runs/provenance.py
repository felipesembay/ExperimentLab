"""Canonical plan/input fingerprints and honest build/runtime provenance."""

import hashlib
import json
import os
import platform
from importlib.metadata import version
from pathlib import Path
from typing import Any

import experimentlab
import experimentlab_api


def digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode()
    ).hexdigest()


def runtime(git_sha: str | None) -> dict[str, Any]:
    if git_sha is None:
        raise ValueError("Analysis execution requires an explicit build commit")
    lock = Path(os.environ.get("EXPERIMENTLAB_LOCK_PATH", "uv.lock"))
    content = lock.read_bytes()
    if not content or len(content) > 5 * 1024 * 1024:
        raise ValueError("Invalid build lock manifest")
    code = hashlib.sha256()
    for package in (experimentlab, experimentlab_api):
        assert package.__file__ is not None
        root = Path(package.__file__).parent
        for file in sorted(root.rglob("*.py")):
            code.update(f"{package.__name__}/{file.relative_to(root)}\0".encode())
            code.update(file.read_bytes())
    return {
        "engine_version": version("experimentlab"),
        "python_version": platform.python_version(),
        "platform": platform.system() + "/" + platform.machine(),
        "git_sha": git_sha,
        "lock_hash": hashlib.sha256(content).hexdigest(),
        "source_sha256": code.hexdigest(),
        "dependencies": {
            p: version(p) for p in ("numpy", "scipy", "pandas", "statsmodels", "pyarrow")
        },
    }
