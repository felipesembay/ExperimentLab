"""Interpretation templates obey docs/statistics/interpretation-rules.md."""

import re

import numpy as np
import pytest

from experimentlab.contracts import (
    AnalysisResult,
    CheckResult,
    CheckStatus,
    Direction,
    QualityReport,
    QualityStatus,
    Severity,
    Sidedness,
)
from experimentlab.interpretation import SUPPORTED_LOCALES, interpret
from experimentlab.stats import (
    BinaryArm,
    bootstrap_ci,
    chi_square_test,
    fisher_exact_test,
    logistic_regression,
    mann_whitney_test,
    permutation_test,
    t_test,
    two_proportion_ztest,
)

FORBIDDEN = [
    r"probability (that )?the null",
    r"null hypothesis is (true|false)",
    r"due to chance",
    r"\bproves?\b",
    r"confirms? (that )?there is no effect",
    r"no effect exists",
    r"chance (that )?the treatment is better",
    r"observed power",
    r"\bprobably\b",
    r"probabilidade de a hipótese nula",
    r"\bprova(m)?\b",
    r"não há efeito",
]

rng = np.random.default_rng(0)
_Y_C, _Y_T = rng.normal(10, 2, 300), rng.normal(10.5, 2, 300)
C, T = BinaryArm("control", 1200, 10_000), BinaryArm("treatment", 1320, 10_000)


def _all_results() -> list[AnalysisResult]:
    return [
        two_proportion_ztest(C, T, practical_threshold=0.005),
        two_proportion_ztest(C, BinaryArm("t", 1205, 10_000), practical_threshold=0.01),
        two_proportion_ztest(C, BinaryArm("t", 1100, 10_000), practical_threshold=0.005),
        two_proportion_ztest(C, T, sidedness=Sidedness.GREATER),
        two_proportion_ztest(BinaryArm("c", 0, 10), BinaryArm("t", 0, 10)),
        fisher_exact_test(BinaryArm("c", 3, 40), BinaryArm("t", 11, 42)),
        chi_square_test((C, T)),
        logistic_regression(np.r_[np.zeros(50), np.ones(50)], np.tile([0, 1], 50)),
        t_test(_Y_C, _Y_T, practical_threshold=0.3),
        t_test(_Y_C, _Y_C + 0.001, practical_threshold=1.0),
        mann_whitney_test(_Y_C, _Y_T),
        bootstrap_ci(_Y_C, _Y_T, n_resamples=1000, seed=1),
        permutation_test(_Y_C, _Y_T, n_resamples=999, seed=1),
    ]


@pytest.mark.parametrize("locale", SUPPORTED_LOCALES)
def test_no_forbidden_phrasing(locale: str) -> None:
    for r in _all_results():
        i = interpret(r, locale=locale).interpretation
        assert i is not None
        text = f"{i.statistical} {i.business}".lower()
        for pattern in FORBIDDEN:
            assert not re.search(pattern, text), (r.method.id, pattern, text)


def test_significant_uncertain_practical() -> None:
    i = interpret(two_proportion_ztest(C, T, practical_threshold=0.005)).interpretation
    assert i is not None
    assert "+1.20 pp" in i.statistical
    assert "95% CI +0.28 pp to +2.12 pp" in i.statistical
    assert "statistically significant at α = 0.05" in i.statistical
    assert "practical relevance is uncertain" in i.statistical
    assert i.business is not None
    assert "smaller than the minimum effect" in i.business


def test_inconclusive_never_reported_as_success() -> None:
    r = two_proportion_ztest(C, BinaryArm("t", 1220, 10_000), practical_threshold=0.01)
    i = interpret(r).interpretation
    assert i is not None
    assert "not evidence of no effect" in i.statistical
    assert "compatible with effects from" in i.statistical
    assert i.business is not None
    assert "do not report it as a success" in i.business


def test_harm_detected() -> None:
    r = two_proportion_ztest(C, BinaryArm("t", 1000, 10_000), practical_threshold=0.005)
    i = interpret(r).interpretation
    assert i is not None
    assert i.business is not None
    assert "harm" in i.business
    # decrease is good for e.g. churn
    good = interpret(r, direction=Direction.DECREASE).interpretation
    assert good is not None
    assert good.business is not None
    assert "candidate for rollout" in good.business


def test_quality_invalid_blocks_business() -> None:
    q = QualityReport(
        overall_status=QualityStatus.INVALID,
        checks=(
            CheckResult(
                id="DQ-09",
                name="SRM",
                status=CheckStatus.FAIL,
                severity=Severity.CRITICAL,
                message="x",
            ),
        ),
        blocks_confirmatory=True,
        summary="x",
    )
    i = interpret(two_proportion_ztest(C, T, practical_threshold=0.001), quality=q).interpretation
    assert i is not None
    assert i.statistical.startswith("Data-quality checks found critical problems")
    assert i.business is not None
    assert "No business recommendation" in i.business
    assert "rollout" not in i.business


@pytest.mark.parametrize(
    ("status", "needle"),
    [
        (QualityStatus.WARNING, "warnings"),
        (QualityStatus.INSUFFICIENT_INFORMATION, "could not run"),
    ],
)
def test_quality_other_states_prefix(status: QualityStatus, needle: str) -> None:
    q = QualityReport(overall_status=status, checks=(), blocks_confirmatory=False, summary="")
    i = interpret(two_proportion_ztest(C, T), quality=q).interpretation
    assert i is not None
    assert needle in i.statistical.split(".")[0]


def test_exploratory_label() -> None:
    i = interpret(
        two_proportion_ztest(C, T, practical_threshold=0.005), exploratory=True
    ).interpretation
    assert i is not None
    assert "exploratory" in i.statistical
    assert i.business is not None
    assert i.business.startswith("This analysis does not match")


def test_pt_br_formatting_and_translation() -> None:
    i = interpret(
        two_proportion_ztest(C, T, practical_threshold=0.005), locale="pt-BR"
    ).interpretation
    assert i is not None
    assert "diferença de proporções" in i.statistical
    assert "+1,20 pp" in i.statistical
    assert "α = 0,05" in i.statistical
    assert "Difference" not in i.statistical
    assert i.locale == "pt-BR"


def test_one_sided_infinite_bound_and_undefined_and_bootstrap() -> None:
    i = interpret(two_proportion_ztest(C, T, sidedness=Sidedness.GREATER)).interpretation
    assert i is not None
    assert "+∞" in i.statistical
    u = interpret(two_proportion_ztest(BinaryArm("c", 0, 10), BinaryArm("t", 0, 10))).interpretation
    assert u is not None
    assert "undefined" in u.statistical
    b = interpret(bootstrap_ci(_Y_C, _Y_T, n_resamples=1000, seed=1)).interpretation
    assert b is not None
    assert "interval for" in b.statistical
    assert "p =" not in b.statistical


def test_not_assessed_without_threshold_and_small_p() -> None:
    r = two_proportion_ztest(BinaryArm("c", 1000, 10_000), BinaryArm("t", 1500, 10_000))
    i = interpret(r).interpretation
    assert i is not None
    assert "(p < 0.0001," in i.statistical
    assert "in less than 0.01% of" in i.statistical
    assert i.business is not None
    assert "No practical threshold" in i.business
    p = interpret(r, locale="pt-BR").interpretation
    assert p is not None
    assert "menos de 0,01%" in p.statistical


def test_unsupported_locale() -> None:
    with pytest.raises(ValueError, match="locale"):
        interpret(two_proportion_ztest(C, T), locale="fr")


def test_estimate_without_ci_and_alpha_override() -> None:
    r = chi_square_test((C, T))
    i = interpret(r, alpha=0.01).interpretation
    assert i is not None
    assert "α = 0.01" in i.statistical
    lr = logistic_regression(np.r_[np.zeros(50), np.ones(50)], np.tile([0, 1], 50))
    li = interpret(lr.model_copy(update={"confidence_interval": None})).interpretation
    assert li is not None
    assert "Estimate of the" in li.statistical


@pytest.mark.parametrize("locale", ["en", "pt-BR"])
def test_family_decision_keeps_raw_tail_probability_separate(locale: str) -> None:
    from experimentlab.contracts import PracticalSignificance
    from experimentlab.stats import adjust_p_values

    raw = two_proportion_ztest(
        BinaryArm("control", 20, 100), BinaryArm("treatment", 33, 100), practical_threshold=0.01
    )
    assert 0 < raw.p_value < 0.05
    family = adjust_p_values([raw.p_value, 0.8, 0.9], "holm")
    assert family.adjusted_p_values[0] > 0.05
    result = interpret(raw, locale=locale, multiplicity=family, comparison_index=0)
    assert result.p_value == raw.p_value
    assert result.practical_significance == PracticalSignificance.NOT_ASSESSED
    text = result.interpretation.statistical
    assert (
        "not statistically significant"
        if locale == "en"
        else "não é estatisticamente significativa"
    ) in text
    assert ("adjusted p-value" if locale == "en" else "p-valor ajustado") in text
    assert ("pointwise" if locale == "en" else "pontuais") in text
    raw_share = f"{raw.p_value * 100:.2f}%".replace(".", "," if locale == "pt-BR" else ".")
    assert raw_share in text


@pytest.mark.parametrize(
    "variant", ["no_family", "missing_index", "wrong_index", "wrong_p", "wrong_alpha"]
)
def test_inconsistent_family_context_is_rejected(variant: str) -> None:
    from experimentlab.stats import adjust_p_values

    raw = two_proportion_ztest(BinaryArm("control", 20, 100), BinaryArm("treatment", 33, 100))
    family = adjust_p_values([raw.p_value, 0.8], "holm")
    arguments = {"multiplicity": family, "comparison_index": 0}
    if variant == "no_family":
        arguments["multiplicity"] = None
    elif variant == "missing_index":
        arguments["comparison_index"] = None
    elif variant == "wrong_index":
        arguments["comparison_index"] = 20
    elif variant == "wrong_p":
        arguments["comparison_index"] = 1
    else:
        arguments["alpha"] = 0.1
    with pytest.raises(ValueError, match=r"[Mm]ultiplicity|comparison_index"):
        interpret(raw, **arguments)
