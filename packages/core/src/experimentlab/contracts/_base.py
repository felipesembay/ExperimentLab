"""Base model configuration shared by all contracts."""

from pydantic import BaseModel, ConfigDict


class FrozenModel(BaseModel):
    """Immutable, strict-schema base model.

    Results are values: once produced by the engine they must not be mutated.
    Unknown fields are rejected so schema drift is caught early.
    NaN/inf are serialized as JSON ``null``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", ser_json_inf_nan="null")
