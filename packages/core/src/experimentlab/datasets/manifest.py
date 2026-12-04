"""Dataset manifests (configs/datasets/*.yaml) — the machine-readable Data Catalog."""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

Classification = Literal["experimental", "observational", "synthetic"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="allow", frozen=True)


class OutcomeEntry(_Model):
    column: str
    type: Literal["binary", "continuous", "count", "ratio"]
    note: str | None = None


class CovariateEntry(_Model):
    column: str
    pre_treatment: bool


class TreatmentEntry(_Model):
    column: str
    control_value: object | None
    arms: list[object]
    expected_allocation: dict[str | int, float] | None = None
    consistency_column: str | None = None


class SourceEntry(_Model):
    type: Literal["kaggle", "url"]
    ref: str  # kaggle "owner/slug" or URL
    file: str
    version: int | None = None


class DatasetManifest(_Model):
    id: str
    name: str
    phase: int
    classification: Classification
    source_urls: list[str] = Field(default_factory=list)
    source: SourceEntry | None = None
    drop_columns: list[str] = Field(default_factory=list)
    redistribution_allowed: bool = False
    license: str | None = None
    license_verified: bool = False
    row_count: int | None = None
    sha256: str | None = None
    experimental_unit: str
    randomization_unit: str
    treatment: TreatmentEntry
    outcomes: list[OutcomeEntry]
    covariates: list[CovariateEntry | str] = Field(default_factory=list)
    post_treatment_columns: list[str] = Field(default_factory=list)
    known_limitations: list[str] = Field(default_factory=list)
    ingestion_blocked_until_license_verified: bool = False

    def pre_treatment_covariates(self) -> list[str]:
        out = []
        for c in self.covariates:
            if isinstance(c, str):
                out.append(c)
            elif c.pre_treatment:
                out.append(c.column)
        return out


def load_manifest(path: str | Path) -> DatasetManifest:
    with Path(path).open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return DatasetManifest.model_validate(data)


def load_catalog(directory: str | Path) -> dict[str, DatasetManifest]:
    manifests = [load_manifest(p) for p in sorted(Path(directory).glob("*.yaml"))]
    catalog = {m.id: m for m in manifests}
    if len(catalog) != len(manifests):
        raise ValueError("duplicate dataset ids in catalog")
    return catalog
