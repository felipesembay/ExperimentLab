"""Generate private, local-only Compose secrets without changing existing values."""

import argparse
import os
import secrets
from pathlib import Path

NAMES = ("db_admin_password", "db_runtime_password", "session_secret")


def prepare(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if directory.is_symlink():
        raise ValueError("Secret directory must not be a symbolic link")
    directory.chmod(0o700)
    for name in NAMES:
        path = directory / name
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o444)
        except FileExistsError:
            if path.is_symlink() or not path.is_file() or len(path.read_text().strip()) < 32:
                raise ValueError(
                    "Existing secret file is invalid; no values were replaced"
                ) from None
            continue
        with os.fdopen(descriptor, "w") as target:
            target.write(secrets.token_urlsafe(48) + "\n")
        # Compose file-backed secrets preserve host modes: readable inside non-root
        # containers; enclosing0700 directory prevents other host users traversing.
        path.chmod(0o444)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path(".local/compose"))
    args = parser.parse_args()
    prepare(args.directory)
    print("Local Compose secrets ready (existing values preserved).")
