"""Prospective power application service; all numerical methods are engine calls."""

from importlib.metadata import version

from experimentlab import power as engine
from experimentlab.contracts import CurvePoint, CurveResult, Direction, DurationResult, PowerResult
from experimentlab_api.power.models import (
    MAX_UNITS,
    Calculation,
    Curve,
    CurveCalculation,
    DesignCurve,
    Duration,
    DurationCurve,
    FixedDesignResult,
    Means,
    MultiArm,
    Proportions,
)

ENGINE_VERSION = version("experimentlab")


class PowerInputError(Exception):
    """Design is invalid/unreachable or exceeds bounded synchronous API support."""


def calculate(
    data: Proportions | Means, *, comparisons: int = 1, correction: str = "bonferroni"
) -> Calculation:
    try:
        if isinstance(data, Proportions):
            assert data.mde is not None or data.solve_for == "mde"
            if data.solve_for == "n":
                assert data.mde is not None
                result = engine.sample_size_two_proportions(
                    data.baseline,
                    data.mde.value,
                    relative=data.mde.type == "relative",
                    direction=data.direction,
                    alpha=data.alpha,
                    power=data.target_power,
                    sidedness=data.sidedness,
                    allocation_ratio=data.allocation_ratio,
                    n_comparisons=comparisons,
                    correction=correction,
                )
                return sized(data, result)
            assert data.n_control is not None
            delta = (
                engine.mde_two_proportions(
                    data.baseline,
                    data.n_control,
                    direction=data.direction,
                    alpha=data.alpha,
                    power=data.target_power,
                    sidedness=data.sidedness,
                    allocation_ratio=data.allocation_ratio,
                )
                if data.solve_for == "mde"
                else (
                    data.mde.value * data.baseline
                    if data.mde and data.mde.type == "relative"
                    else data.mde.value
                    if data.mde
                    else 0
                )
            )
            attained = (
                engine.power_two_proportions(
                    data.baseline,
                    delta,
                    data.n_control,
                    direction=data.direction,
                    alpha=data.alpha,
                    sidedness=data.sidedness,
                    allocation_ratio=data.allocation_ratio,
                )
                if data.solve_for == "power"
                else data.target_power
            )
            p_t = (
                data.baseline + delta
                if data.direction == Direction.INCREASE
                else data.baseline - delta
            )
            minimum = min(
                data.n_control * data.baseline,
                data.n_control * (1 - data.baseline),
                data.n_control * data.allocation_ratio * p_t,
                data.n_control * data.allocation_ratio * (1 - p_t),
            )
            warnings = (
                (
                    "Expected successes or failures below 10 in an arm: the normal approximation "
                    "may be inaccurate; prefer exact or simulation-based power.",
                )
                if minimum < 10
                else ()
            )
            return fixed(
                data,
                delta,
                delta / data.baseline,
                attained,
                "normal_approx_pooled_h0_unpooled_h1",
                warnings,
            )
        if data.solve_for == "n":
            result = engine.sample_size_two_means(
                data.absolute_effect,
                data.sd_control,
                sd_treatment=data.sd_treatment,
                baseline_mean=data.baseline_mean,
                alpha=data.alpha,
                power=data.target_power,
                sidedness=data.sidedness,
                allocation_ratio=data.allocation_ratio,
                equal_variances=data.equal_variances,
                n_comparisons=comparisons,
                correction=correction,
            )
            return sized(data, result)
        assert data.n_control is not None
        delta = (
            engine.mde_two_means(
                data.sd_control,
                data.n_control,
                sd_treatment=data.sd_treatment,
                alpha=data.alpha,
                power=data.target_power,
                sidedness=data.sidedness,
                allocation_ratio=data.allocation_ratio,
                equal_variances=data.equal_variances,
            )
            if data.solve_for == "mde"
            else data.absolute_effect
        )
        attained = (
            engine.power_two_means(
                delta,
                data.sd_control,
                data.n_control,
                sd_treatment=data.sd_treatment,
                alpha=data.alpha,
                sidedness=data.sidedness,
                allocation_ratio=data.allocation_ratio,
                equal_variances=data.equal_variances,
            )
            if data.solve_for == "power"
            else data.target_power
        )
        warnings = (
            ("Fewer than 30 units per arm: the t approximation relies on near-normal outcomes.",)
            if min(data.n_control, data.n_control * data.allocation_ratio) < 30
            else ()
        )
        return fixed(
            data,
            delta,
            delta / data.baseline_mean if data.baseline_mean else None,
            attained,
            "noncentral_t_student" if data.equal_variances else "noncentral_t_welch",
            warnings,
        )
    except (ValueError, ArithmeticError):
        raise PowerInputError() from None


def sized(data: Proportions | Means, result: PowerResult) -> Calculation:
    if data.cluster:
        result = engine.apply_design_effect(result, **data.cluster.model_dump())
    if result.n_total > MAX_UNITS:
        raise PowerInputError()
    return Calculation(
        solve_for="n", direction=data.direction, engine_version=ENGINE_VERSION, result=result
    )


def fixed(
    data: Proportions | Means,
    delta: float,
    relative: float | None,
    power: float,
    method: str,
    warnings: tuple[str, ...],
) -> Calculation:
    assert data.n_control is not None
    assert data.solve_for in {"power", "mde"}
    result = FixedDesignResult(
        kind=data.solve_for,
        method=method,
        metric_type=data.metric_type,
        sidedness=data.sidedness,
        direction=data.direction,
        alpha=data.alpha,
        power=power,
        n_control=data.n_control,
        n_treatment=data.n_control * data.allocation_ratio,
        n_total=data.n_control * (1 + data.allocation_ratio),
        allocation_ratio=data.allocation_ratio,
        mde_absolute=delta,
        mde_relative=relative,
        assumptions=(
            "Independent units randomized to arms; historical inputs fixed before outcomes.",
            "Planned treatment count is n_control times allocation_ratio; "
            "fractional counts are a model approximation.",
            (
                "Historical baseline and normal approximation to independent proportions."
                if isinstance(data, Proportions)
                else "Historical SDs; noncentral-t approximation for independent means."
            ),
        ),
        warnings=warnings,
    )
    return Calculation(
        solve_for=data.solve_for,
        direction=data.direction,
        engine_version=ENGINE_VERSION,
        result=result,
    )


def multi_arm(data: MultiArm) -> Calculation:
    ratio = (
        engine.sqrt_m_allocation_ratio(data.n_treatments)
        if data.sqrt_m_allocation
        else data.design.allocation_ratio
    )
    design = type(data.design).model_validate(
        {**data.design.model_dump(), "allocation_ratio": ratio}
    )
    result = calculate(design, comparisons=data.n_treatments, correction=data.correction)
    if data.sqrt_m_allocation:
        assert isinstance(result.result, PowerResult)
        detail = result.result.model_copy(
            update={
                "warnings": (
                    *result.result.warnings,
                    "Control allocation sqrt(m) is a heuristic, "
                    "not a general optimality guarantee.",
                )
            }
        )
        result = result.model_copy(update={"result": detail})
    return result


def duration(data: Duration) -> Calculation:
    try:
        result = engine.experiment_duration(**data.model_dump())
        if result.weeks_rounded_days > MAX_UNITS:
            raise PowerInputError()
        return Calculation(solve_for="duration", engine_version=ENGINE_VERSION, result=result)
    except (ValueError, ArithmeticError):
        raise PowerInputError() from None


def curve(data: Curve) -> CurveCalculation:
    if isinstance(data, DurationCurve):
        calculations = tuple(
            duration(
                Duration.model_validate(
                    {**data.design.model_dump(), "daily_eligible_traffic": value}
                )
            )
            for value in data.values
        )
        duration_points = []
        for x, calculation in zip(data.values, calculations, strict=True):
            assert isinstance(calculation.result, DurationResult)
            duration_points.append(CurvePoint(x=x, y=calculation.result.days))
        points = tuple(duration_points)
        return CurveCalculation(
            engine_version=ENGINE_VERSION,
            curve=CurveResult(x_name="daily_eligible_traffic", y_name="days", points=points),
            calculations=calculations,
        )
    assert isinstance(data, DesignCurve)
    designs = []
    for value in data.values:
        payload = data.design.model_dump()
        if data.kind == "power_vs_sample_size":
            payload["n_control"] = int(value)
        else:
            assert data.design.mde is not None
            payload["mde"] = {"type": data.design.mde.type, "value": value}
        try:
            designs.append(type(data.design).model_validate(payload))
        except ValueError:
            raise PowerInputError() from None
    calculations = tuple(calculate(design) for design in designs)
    design_points = []
    for x, calculation in zip(data.values, calculations, strict=True):
        assert isinstance(calculation.result, (PowerResult, FixedDesignResult))
        value = (
            calculation.result.n_total
            if data.kind == "sample_size_vs_mde"
            else calculation.result.power
        )
        design_points.append(CurvePoint(x=x, y=value))
    points = tuple(design_points)
    relative = data.design.mde is not None and data.design.mde.type == "relative"
    x_name = (
        "n_control"
        if data.kind == "power_vs_sample_size"
        else "mde_relative"
        if relative
        else "mde_absolute"
    )
    return CurveCalculation(
        engine_version=ENGINE_VERSION,
        curve=CurveResult(
            x_name=x_name,
            y_name="n_total" if data.kind == "sample_size_vs_mde" else "power",
            points=points,
        ),
        calculations=calculations,
    )
