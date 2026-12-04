"""Multiple-comparison adjustment result."""

from pydantic import Field, model_validator

from experimentlab.contracts._base import FrozenModel


class MultipleComparisonResult(FrozenModel):
    method: str
    alpha: float = Field(gt=0.0, lt=1.0)
    error_rate: str = Field(description="FWER or FDR")
    labels: tuple[str, ...]
    p_values: tuple[float, ...]
    adjusted_p_values: tuple[float, ...]
    reject: tuple[bool, ...]

    @model_validator(mode="after")
    def _lengths(self) -> "MultipleComparisonResult":
        n = len(self.labels)
        if not (len(self.p_values) == len(self.adjusted_p_values) == len(self.reject) == n):
            raise ValueError("labels, p_values, adjusted_p_values and reject must align")
        return self
