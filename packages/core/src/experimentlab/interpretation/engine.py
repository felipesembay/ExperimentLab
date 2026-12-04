"""Deterministic interpretation of AnalysisResult (ADR-0009).

Text is assembled only from fields of the result (and optional QualityReport), using
the templates in ``templates.py``; wording rules: docs/statistics/interpretation-rules.md.
"""

from dataclasses import dataclass

from experimentlab.contracts import (
    AnalysisResult,
    ConfidenceInterval,
    Direction,
    Interpretation,
    MultipleComparisonResult,
    PracticalSignificance,
    QualityReport,
    QualityStatus,
)
from experimentlab.interpretation.templates import (
    ESTIMANDS,
    QUALITY_KEY,
    SUPPORTED_LOCALES,
    TEMPLATES,
)

_PP_METHODS = {"two_proportion_ztest"}
_DECIMAL = {"en": ".", "pt-BR": ","}


@dataclass(frozen=True)
class _Fmt:
    """Number formatting for one result/locale."""

    decimal: str
    percent_points: bool = False
    percent: bool = False
    unit: str = ""

    def __call__(self, value: float | None) -> str:
        if value is None:
            return "—"
        if self.percent_points:
            text = f"{value * 100:+.2f} pp"
        elif self.percent:
            text = f"{value * 100:+.1f}%"
        else:
            text = f"{value:+.4g} {self.unit}".strip()
        return text.replace(".", self.decimal)

    def bound(self, ci: ConfidenceInterval, which: str) -> str:
        v = ci.lower if which == "lower" else ci.upper
        if v is None:
            return "−∞" if which == "lower" else "+∞"
        return self(v)


def _fmt_p(p: float, locale: str) -> tuple[str, str]:
    """Return (p expression, share of repeated experiments) for the p-value sentence."""
    dec = _DECIMAL[locale]
    pt = locale == "pt-BR"
    if p < 1e-4:
        return f"p < 0{dec}0001", ("menos de" if pt else "less than") + f" 0{dec}01%"
    about = "cerca de" if pt else "about"
    return f"p = {p:.4f}".replace(".", dec), f"{about} {p * 100:.2f}%".replace(".", dec)


def _business_key(ps: PracticalSignificance, estimate: float | None, direction: Direction) -> str:
    if ps is PracticalSignificance.NOT_ASSESSED:
        return "biz_not_assessed"
    if ps is PracticalSignificance.INCONCLUSIVE:
        return "biz_inconclusive"
    if ps is PracticalSignificance.NO_PRACTICAL_EFFECT_SUPPORTED:
        return "biz_no_effect"
    good = estimate is not None and (
        estimate > 0 if direction is Direction.INCREASE else estimate < 0
    )
    if not good:
        return "biz_harm"
    if ps is PracticalSignificance.SIGNIFICANT_AND_PRACTICAL:
        return "biz_ship_candidate"
    if ps is PracticalSignificance.SIGNIFICANT_PRACTICAL_UNCERTAIN:
        return "biz_uncertain"
    return "biz_small"


def _alpha(result: AnalysisResult, alpha: float | None) -> float:
    if alpha is not None:
        return alpha
    raw = result.provenance.params.get("alpha", 0.05)
    return float(raw) if isinstance(raw, int | float) else 0.05


def _point_estimate(result: AnalysisResult) -> float | None:
    if result.lift is not None:
        return result.lift.absolute.estimate
    if result.method.id == "mann_whitney_u":
        hl = result.extra.get("hodges_lehmann_shift")
        return float(hl) if isinstance(hl, int | float) else None
    if result.method.id == "fisher_exact" and result.effect_size is not None:
        return result.effect_size.value
    if result.statistic is not None and result.method.id.startswith("bootstrap"):
        return result.statistic.value
    return None


def interpret(
    result: AnalysisResult,
    *,
    locale: str = "en",
    quality: QualityReport | None = None,
    alpha: float | None = None,
    direction: Direction = Direction.INCREASE,
    unit: str = "",
    exploratory: bool = False,
    multiplicity: MultipleComparisonResult | None = None,
    comparison_index: int | None = None,
) -> AnalysisResult:
    """Return a copy of ``result`` with deterministic statistical and business text."""
    if locale not in SUPPORTED_LOCALES:
        raise ValueError(f"unsupported locale {locale!r}; supported: {SUPPORTED_LOCALES}")
    t = TEMPLATES[locale]
    a = _alpha(result, alpha)
    if multiplicity is None and comparison_index is not None:
        raise ValueError("comparison_index requires a declared multiplicity result")
    if multiplicity is not None and (
        comparison_index is None
        or not 0 <= comparison_index < len(multiplicity.p_values)
        or result.p_value != multiplicity.p_values[comparison_index]
        or a != multiplicity.alpha
    ):
        raise ValueError("Multiplicity context does not match this result and alpha")
    practical = (
        PracticalSignificance.NOT_ASSESSED
        if multiplicity is not None and len(multiplicity.p_values) > 1
        else result.practical_significance
    )
    a_txt = f"{a:g}".replace(".", _DECIMAL[locale])
    estimand = ESTIMANDS.get(result.method.id, {}).get(locale, result.estimand)
    main = _Fmt(_DECIMAL[locale], percent_points=result.method.id in _PP_METHODS, unit=unit)
    pct = _Fmt(_DECIMAL[locale], percent=True)

    parts: list[str] = []
    blocked = quality is not None and quality.overall_status is QualityStatus.INVALID
    if quality is not None and quality.overall_status in QUALITY_KEY:
        parts.append(t[QUALITY_KEY[quality.overall_status]])
    if exploratory:
        parts.append(t["exploratory"])

    ci = result.confidence_interval
    estimate = _point_estimate(result)
    level = f"{(ci.level if ci else 1 - a) * 100:g}"
    if ci is not None:
        key = "estimate" if result.lift is not None else "ci_only"
        parts.append(
            t[key].format(
                estimand=estimand,
                estimate=main(estimate),
                level=level,
                lower=main.bound(ci, "lower"),
                upper=main.bound(ci, "upper"),
            )
        )
    elif estimate is not None:
        parts.append(t["estimate_no_ci"].format(estimand=estimand, estimate=main(estimate)))

    if result.lift is not None and result.lift.relative.estimate is not None:
        rci = result.lift.relative.ci
        parts.append(
            t["relative"].format(
                estimate=pct(result.lift.relative.estimate),
                level=level,
                lower=pct.bound(rci, "lower") if rci else "—",
                upper=pct.bound(rci, "upper") if rci else "—",
            )
        )

    if result.p_value is not None:
        p_txt, p_pct = _fmt_p(result.p_value, locale)
        parts.append(t["p_value"].format(p=p_txt, p_pct=p_pct))
        decision_p = result.p_value
        if multiplicity is not None:
            assert comparison_index is not None
            decision_p = multiplicity.adjusted_p_values[comparison_index]
            adjusted_text, _ = _fmt_p(decision_p, locale)
            parts.append(
                t["family_adjustment"].format(
                    method=multiplicity.method,
                    p=adjusted_text,
                    size=len(multiplicity.p_values),
                    error_rate=multiplicity.error_rate,
                )
            )
        if decision_p <= a:
            parts.append(t["significant"].format(alpha=a_txt))
        elif (
            ci is not None
            and ci.lower is not None
            and ci.upper is not None
            and result.lift is not None
        ):
            parts.append(
                t["not_significant"].format(
                    alpha=a_txt, lower=main.bound(ci, "lower"), upper=main.bound(ci, "upper")
                )
            )
        else:
            parts.append(t["not_significant_no_ci"].format(alpha=a_txt))
    elif not result.method.id.startswith("bootstrap"):
        parts.append(t["p_undefined"])

    ps_text = t[practical.value]
    if ps_text:
        parts.append(ps_text)

    if blocked:
        business = t["biz_blocked"]
    else:
        business = t[_business_key(practical, estimate, direction)]
        if exploratory:
            business = t["exploratory"] + " " + business
    return result.model_copy(
        update={
            "practical_significance": practical,
            "interpretation": Interpretation(
                statistical=" ".join(parts), business=business, locale=locale
            ),
        }
    )
