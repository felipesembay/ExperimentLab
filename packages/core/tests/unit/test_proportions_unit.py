import numpy as np
import pandas as pd
import pytest

from experimentlab.contracts import (
    AssumptionStatus,
    ConfidenceInterval,
    PracticalSignificance,
    Sidedness,
)
from experimentlab.stats import (
    BinaryArm,
    binary_counts,
    chi_square_test,
    logistic_regression,
    odds_ratio_woolf,
    relative_risk_ci,
    two_proportion_ztest,
)
from experimentlab.stats._common import classify_practical


def test_arm_validation() -> None:
    with pytest.raises(ValueError, match="n must be"):
        BinaryArm("a", 0, 0)
    with pytest.raises(ValueError, match="successes"):
        BinaryArm("a", 5, 3)


def test_no_variation_gives_undefined_test() -> None:
    r = two_proportion_ztest(BinaryArm("c", 0, 50), BinaryArm("t", 0, 50))
    assert r.p_value is None
    assert any("No variation" in w for w in r.warnings)
    assert r.lift is not None
    assert r.lift.relative.estimate is None


def test_small_counts_flagged() -> None:
    r = two_proportion_ztest(BinaryArm("c", 2, 40), BinaryArm("t", 6, 40))
    assert r.assumptions[1].status is AssumptionStatus.VIOLATED
    assert any(d.id == "small_counts" for d in r.diagnostics)


def test_one_sided_ci_has_open_bound() -> None:
    c, t = BinaryArm("c", 100, 1000), BinaryArm("t", 130, 1000)
    g = two_proportion_ztest(c, t, sidedness=Sidedness.GREATER)
    assert g.confidence_interval is not None
    assert g.confidence_interval.upper is None
    lo = two_proportion_ztest(c, t, sidedness=Sidedness.LESS, ci_method="newcombe")
    assert lo.confidence_interval is not None
    assert lo.confidence_interval.lower is None
    gn = two_proportion_ztest(c, t, sidedness=Sidedness.GREATER, ci_method="newcombe")
    assert gn.confidence_interval is not None
    assert gn.confidence_interval.upper is None
    with pytest.raises(ValueError, match="ci_method"):
        two_proportion_ztest(c, t, ci_method="exact")


def test_zero_cells() -> None:
    c, t = BinaryArm("c", 0, 30), BinaryArm("t", 4, 30)
    assert relative_risk_ci(c, t, 0.05, Sidedness.TWO_SIDED) is None
    _, _, corrected = odds_ratio_woolf(c, t, 0.05)
    assert corrected
    r = two_proportion_ztest(t, BinaryArm("t2", 0, 30))
    assert any("relative-lift CI" in w for w in r.warnings) or any(
        "Haldane" in w for w in r.warnings
    )


def test_alpha_validation() -> None:
    with pytest.raises(ValueError, match="alpha"):
        two_proportion_ztest(BinaryArm("c", 1, 2), BinaryArm("t", 1, 2), alpha=1.0)


def _ci(lo: float | None, hi: float | None) -> ConfidenceInterval:
    return ConfidenceInterval(level=0.95, lower=lo, upper=hi, method="x")


@pytest.mark.parametrize(
    ("lo", "hi", "est", "expected"),
    [
        (0.02, 0.06, 0.04, PracticalSignificance.SIGNIFICANT_AND_PRACTICAL),
        (-0.06, -0.02, -0.04, PracticalSignificance.SIGNIFICANT_AND_PRACTICAL),
        (0.001, 0.03, 0.01, PracticalSignificance.SIGNIFICANT_NOT_PRACTICAL),
        (0.01, 0.05, 0.03, PracticalSignificance.SIGNIFICANT_PRACTICAL_UNCERTAIN),
        (-0.01, 0.01, 0.0, PracticalSignificance.NO_PRACTICAL_EFFECT_SUPPORTED),
        (-0.01, 0.05, 0.02, PracticalSignificance.INCONCLUSIVE),
        (0.001, None, 0.03, PracticalSignificance.SIGNIFICANT_PRACTICAL_UNCERTAIN),
        (-0.001, None, 0.03, PracticalSignificance.INCONCLUSIVE),
    ],
)
def test_classify_practical(
    lo: float | None, hi: float | None, est: float, expected: PracticalSignificance
) -> None:
    assert classify_practical(_ci(lo, hi), est, 0.02) is expected


def test_classify_practical_not_assessed_and_invalid() -> None:
    assert classify_practical(_ci(0, 1), 0.5, None) is PracticalSignificance.NOT_ASSESSED
    with pytest.raises(ValueError, match="positive"):
        classify_practical(_ci(0, 1), 0.5, -1.0)


def test_chi_square_small_expected_warning_and_min_arms() -> None:
    r = chi_square_test((BinaryArm("a", 1, 10), BinaryArm("b", 3, 10)))
    assert r.warnings
    with pytest.raises(ValueError, match="two arms"):
        chi_square_test((BinaryArm("a", 1, 10),))


def test_binary_counts_validation() -> None:
    with pytest.raises(ValueError, match="same length"):
        binary_counts([1, 0], ["a"], "a", "b")
    with pytest.raises(ValueError, match="0/1"):
        binary_counts([2, 0], ["a", "b"], "a", "b")


def test_logistic_validation_and_one_sided() -> None:
    y = np.array([0, 1, 0, 1, 1, 0, 1, 1])
    t = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    with pytest.raises(ValueError, match="same length"):
        logistic_regression(y, t[:-1])
    with pytest.raises(ValueError, match="indicator"):
        logistic_regression(y, t * 2)
    with pytest.raises(ValueError, match="outcome"):
        logistic_regression(y * 2, t)
    with pytest.raises(ValueError, match="one row"):
        logistic_regression(y, t, pd.DataFrame({"x": [1.0]}))
    g = logistic_regression(y, t, sidedness=Sidedness.GREATER)
    assert g.confidence_interval is not None
    assert g.confidence_interval.upper is None
    lo = logistic_regression(
        y, t, pd.DataFrame({"seg": list("abababab")}), sidedness=Sidedness.LESS
    )
    assert lo.confidence_interval is not None
    assert lo.confidence_interval.lower is None
    assert "Conditional" in lo.estimand
