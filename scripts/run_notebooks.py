"""Execute jupytext notebooks in notebooks/ and write executed .ipynb next to them.

Usage: uv run --group notebooks python scripts/run_notebooks.py [name ...]
"""

import sys
from pathlib import Path

import jupytext
from nbclient import NotebookClient

NB_DIR = Path(__file__).resolve().parents[1] / "notebooks"


def main(names: list[str]) -> None:
    paths = [NB_DIR / f"{n}.py" for n in names] if names else sorted(NB_DIR.glob("[0-9]*.py"))
    for path in paths:
        nb = jupytext.read(path)
        NotebookClient(
            nb, timeout=900, kernel_name="python3", resources={"metadata": {"path": str(NB_DIR)}}
        ).execute()
        out = path.with_suffix(".ipynb")
        jupytext.write(nb, out)
        print(f"executed {path.name} -> {out.name}")


if __name__ == "__main__":
    main(sys.argv[1:])
