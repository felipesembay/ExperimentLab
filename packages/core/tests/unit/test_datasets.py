from pathlib import Path

import pytest
from pydantic import ValidationError

from experimentlab.datasets import load_catalog, load_manifest, sha256_file, verify_sha256

CATALOG = Path(__file__).resolve().parents[4] / "configs" / "datasets"


def test_repository_catalog_is_valid() -> None:
    catalog = load_catalog(CATALOG)
    assert {"marketing_ab", "cookie_cats", "criteo_uplift_v21", "hillstrom"} <= set(catalog)
    criteo = catalog["criteo_uplift_v21"]
    assert "exposure" in criteo.post_treatment_columns
    assert "exposure" not in criteo.pre_treatment_covariates()
    marketing = catalog["marketing_ab"]
    assert marketing.treatment.expected_allocation is None  # SRM must be insufficient info
    assert catalog["landing_page_ab_data"].ingestion_blocked_until_license_verified
    hill = catalog["hillstrom"]
    assert "recency" in hill.pre_treatment_covariates()


def test_manifest_validation(tmp_path: Path) -> None:
    p = tmp_path / "bad.yaml"
    p.write_text("id: x\nname: y\nphase: 1\nclassification: imaginary\n")
    with pytest.raises(ValidationError):
        load_manifest(p)


def test_duplicate_ids(tmp_path: Path) -> None:
    src = (CATALOG / "cookie_cats.yaml").read_text()
    (tmp_path / "a.yaml").write_text(src)
    (tmp_path / "b.yaml").write_text(src)
    with pytest.raises(ValueError, match="duplicate"):
        load_catalog(tmp_path)


def test_checksum(tmp_path: Path) -> None:
    p = tmp_path / "f.txt"
    p.write_bytes(b"abc")
    digest = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert sha256_file(p) == digest
    verify_sha256(p, digest.upper())
    with pytest.raises(ValueError, match="mismatch"):
        verify_sha256(p, "0" * 64)


def test_standardize_and_parquet(tmp_path: Path) -> None:
    import pandas as pd

    from experimentlab.datasets import snake_case, standardize, write_parquet

    assert snake_case("user id") == "user_id"
    assert snake_case("most ads hour") == "most_ads_hour"
    assert snake_case("SalesInThousands") == "sales_in_thousands"
    df = pd.DataFrame({"Unnamed: 0": [0, 1], "user id": [1, 1], "converted": [True, False]})
    out, rename = standardize(df, ["Unnamed: 0"])
    assert list(out.columns) == ["user_id", "converted"]
    assert len(out) == 2  # duplicates kept: quality module reports them
    assert str(out["converted"].dtype) == "int8"
    assert rename["user id"] == "user_id"
    sha = write_parquet(out, tmp_path / "x" / "d.parquet")
    assert len(sha) == 64
    assert pd.read_parquet(tmp_path / "x" / "d.parquet").equals(out)
    with pytest.raises(KeyError, match="drop_columns"):
        standardize(df, ["nope"])
    with pytest.raises(ValueError, match="collide"):
        standardize(pd.DataFrame({"a b": [1], "a_b": [2]}))
