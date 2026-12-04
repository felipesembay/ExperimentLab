"""Upload limits and versioned column-role contracts, separate from inference."""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from experimentlab_api.storage import Classification

Column = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[a-z0-9_]+$")]


class UploadSettings(BaseSettings):
    model_config = SettingsConfigDict(populate_by_name=True, frozen=True, extra="ignore")
    max_mb: int = Field(default=20, ge=1, le=128, validation_alias="MAX_UPLOAD_MB")
    max_rows: int = Field(default=200000, ge=1, le=1000000, validation_alias="MAX_UPLOAD_ROWS")
    max_columns: int = Field(default=128, ge=1, le=256, validation_alias="MAX_UPLOAD_COLUMNS")
    max_cells: int = Field(default=2000000, ge=1, le=10000000, validation_alias="MAX_UPLOAD_CELLS")
    max_decoded_bytes: int = Field(
        default=64 * 1024 * 1024,
        ge=1024,
        le=256 * 1024 * 1024,
        validation_alias="MAX_UPLOAD_DECODED_BYTES",
    )
    max_cell_bytes: int = Field(
        default=65536, ge=1, le=131072, validation_alias="MAX_UPLOAD_CELL_BYTES"
    )

    concurrent_uploads: int = Field(default=1, ge=1, le=4, validation_alias="MAX_UPLOAD_CONCURRENT")

    @property
    def max_bytes(self) -> int:
        return self.max_mb * 1024 * 1024


class UploadMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(min_length=1, max_length=200, pattern=r"^[^\x00-\x1f\x7f]+$")
    classification: str = Field(pattern=r"^(experimental|observational|synthetic)$")
    license: str | None = Field(default=None, max_length=500, pattern=r"^[^\x00-\x1f\x7f]*$")

    @field_validator("name")
    @classmethod
    def meaningful_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Dataset name must not be blank")
        return value


class ColumnMapping(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)
    user_id: Column
    treatment: Column
    outcomes: tuple[Column, ...] = Field(min_length=1, max_length=32)
    timestamp: Column | None = None
    revenue: Column | None = None
    session_id: Column | None = None
    cluster_id: Column | None = None
    covariates: tuple[Column, ...] = Field(default=(), max_length=64)
    pre_experiment_metrics: tuple[Column, ...] = Field(default=(), max_length=64)
    treatment_labels: dict[str, str] = Field(min_length=2, max_length=32)

    @model_validator(mode="after")
    def consistent_roles(self) -> "ColumnMapping":
        for columns in (self.outcomes, self.covariates, self.pre_experiment_metrics):
            if len(set(columns)) != len(columns):
                raise ValueError("Repeated role columns")
        if set(self.outcomes) & (set(self.covariates) | set(self.pre_experiment_metrics)):
            raise ValueError("Outcome columns cannot be declared as pre-treatment covariates")
        if self.user_id == self.treatment or {self.user_id, self.treatment} & set(self.outcomes):
            raise ValueError("Unit, treatment and outcome roles must be distinct")
        if any(
            not raw
            or len(raw) > 128
            or not arm
            or len(arm) > 64
            or any(ord(c) < 32 for c in raw + arm)
            for raw, arm in self.treatment_labels.items()
        ):
            raise ValueError("Invalid treatment label")
        if len(set(self.treatment_labels.values())) < 2:
            raise ValueError("At least two declared arms required")
        return self

    def columns(self) -> set[str]:
        optional = (self.timestamp, self.revenue, self.session_id, self.cluster_id)
        return {
            self.user_id,
            self.treatment,
            *self.outcomes,
            *self.covariates,
            *self.pre_experiment_metrics,
            *(value for value in optional if value is not None),
        }


class DatasetInfo(BaseModel):
    id: UUID
    owner_id: UUID | None
    name: str
    source: Literal["upload", "public", "synthetic"]
    classification: Classification
    license: str | None
    created_at: datetime


class VersionInfo(BaseModel):
    id: UUID
    dataset_id: UUID
    version: int
    format: Literal["parquet"]
    sha256: str
    row_count: int
    column_schema: dict[str, str] = Field(alias="schema")
    created_at: datetime


class UploadResult(BaseModel):
    dataset: DatasetInfo
    version: VersionInfo


class DatasetDetail(BaseModel):
    dataset: DatasetInfo
    versions: list[VersionInfo]


class DatasetList(BaseModel):
    datasets: list[DatasetInfo]


class PreviewResult(BaseModel):
    dataset_version_id: UUID
    classification: Classification
    column_schema: dict[str, str] = Field(alias="schema")
    rows: list[dict[str, Any]]
    row_count: int
    display_only: bool
    spreadsheet_strings_escaped: bool
    truncated_cells: bool


class MappingInfo(BaseModel):
    id: UUID
    dataset_version_id: UUID
    mapping: ColumnMapping
    created_at: datetime


class MappingList(BaseModel):
    mappings: list[MappingInfo]
