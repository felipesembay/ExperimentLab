"""Bronze → silver standardization (no row-level cleaning).

Silver keeps every row: duplicates, invalid assignments and missing values are
*reported* by the quality module, never silently removed here.
"""

import re
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from experimentlab.datasets.checksum import sha256_file


def snake_case(name: str) -> str:
    s = re.sub(r"[^0-9a-zA-Z]+", "_", name.strip())
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    return s.strip("_").lower()


def standardize(
    df: pd.DataFrame, drop_columns: list[str] | None = None
) -> tuple[pd.DataFrame, dict[str, str]]:
    """Snake-case column names, booleans → int8; drop declared artefact columns only."""
    drop_columns = drop_columns or []
    unknown = [c for c in drop_columns if c not in df.columns]
    if unknown:
        raise KeyError(f"drop_columns not in data: {unknown}")
    out = df.drop(columns=drop_columns)
    rename = {c: snake_case(str(c)) for c in out.columns}
    if len(set(rename.values())) != len(rename):
        raise ValueError("column names collide after snake_case conversion")
    out = out.rename(columns=rename)
    for col in out.columns:
        if out[col].dtype == bool:
            out[col] = out[col].astype("int8")
    return out, rename


def write_parquet(df: pd.DataFrame, path: str | Path) -> str:
    """Write Parquet (zstd) and return its sha256."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    table = pa.Table.from_pandas(df, preserve_index=False)
    pq.write_table(table, path, compression="zstd")
    return sha256_file(path)
