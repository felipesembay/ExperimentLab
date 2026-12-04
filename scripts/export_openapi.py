"""Export the API's OpenAPI document for the web client's generated TypeScript types.

Usage: uv run python scripts/export_openapi.py [--check]

Writes apps/web/openapi.json deterministically (sorted keys). The web app turns it
into src/lib/api/schema.d.ts with `pnpm api:types`. With --check, exits non-zero
when the committed document differs from the current API (CI drift guard).
No server, database or credentials are needed: the document is built in-process.
"""

import argparse
import json
import sys
from pathlib import Path

from experimentlab_api.main import create_app
from experimentlab_api.settings import Settings

OUT = Path(__file__).resolve().parents[1] / "apps" / "web" / "openapi.json"


def render() -> str:
    # Health/version/docs need no DB or auth configuration (dotenv is never loaded).
    app = create_app(Settings())
    return json.dumps(app.openapi(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if the file is stale")
    args = parser.parse_args()
    document = render()
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != document:
            print(f"{OUT} is stale: run `make web-api-types`", file=sys.stderr)
            return 1
        print(f"{OUT.name} is up to date")
        return 0
    OUT.write_text(document, encoding="utf-8")
    print(f"wrote {OUT.relative_to(OUT.parents[2])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
