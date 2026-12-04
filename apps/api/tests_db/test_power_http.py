"""Prospective API/engine agreement and real-session security; synthetic design inputs."""

from collections.abc import Iterator
from importlib.metadata import version
from typing import Any

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from test_auth import account, bootstrap
from test_auth import auth as auth
from test_auth import auth_database as auth_database

from experimentlab import power as engine
from experimentlab.contracts import Direction, Sidedness
from experimentlab_api.auth.service import AuthService
from experimentlab_api.db import schema as s
from experimentlab_api.main import create_app
from experimentlab_api.settings import Settings

ORIGIN = "https://synthetic.example.com"
BINARY = {"baseline": 0.1, "mde": {"type": "absolute", "value": 0.02}}
MEANS = {"sd_control": 2.0, "mde": {"type": "absolute", "value": 0.5}}


@pytest.fixture
def client(auth: AuthService) -> Iterator[tuple[TestClient, dict[str, str]]]:
    with TestClient(
        create_app(Settings(cors_allowed_origins=(ORIGIN,)), auth=auth), base_url=ORIGIN
    ) as c:
        yield c, bootstrap(c)


def post(client: tuple, route: str, body: dict) -> dict:
    c, headers = client
    response = c.post(f"/api/v1/power/{route}", headers=headers, json=body)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["purpose"] == "prospective"
    assert result["engine_version"] == version("experimentlab")
    return result


@pytest.mark.parametrize("relative", [False, True])
@pytest.mark.parametrize(
    ("sidedness", "direction"),
    [
        ("greater", "increase"),
        ("less", "decrease"),
        ("two-sided", "increase"),
        ("two-sided", "decrease"),
    ],
)
def test_binary_sizing_matches_engine(
    client: tuple, relative: bool, direction: str, sidedness: str
) -> None:
    effect = 0.1 if relative else 0.02
    request = {
        "baseline": 0.2,
        "mde": {"type": "relative" if relative else "absolute", "value": effect},
        "direction": direction,
        "sidedness": sidedness,
        "allocation_ratio": 1.5,
    }
    expected = engine.sample_size_two_proportions(
        0.2,
        effect,
        relative=relative,
        direction=Direction(direction),
        sidedness=Sidedness(sidedness),
        allocation_ratio=1.5,
    )
    response = post(client, "two-proportions", request)
    assert response["direction"] == direction
    assert response["result"] == expected.model_dump(mode="json")


@pytest.mark.parametrize("equal", [False, True])
@pytest.mark.parametrize("relative", [False, True])
def test_means_sizing_matches_engine(client: tuple, equal: bool, relative: bool) -> None:
    request = {
        **MEANS,
        "sd_treatment": 2.0 if equal else 3.0,
        "baseline_mean": 5.0,
        "equal_variances": equal,
        "sidedness": "greater",
        "allocation_ratio": 0.7,
        "mde": {"type": "relative" if relative else "absolute", "value": 0.1 if relative else 0.5},
    }
    expected = engine.sample_size_two_means(
        0.5,
        2.0,
        sd_treatment=2.0 if equal else 3.0,
        baseline_mean=5.0,
        equal_variances=equal,
        sidedness=Sidedness.GREATER,
        allocation_ratio=0.7,
    )
    assert post(client, "two-means", request)["result"] == expected.model_dump(mode="json")


@pytest.mark.parametrize("metric", ["binary", "continuous"])
@pytest.mark.parametrize("unknown", ["power", "mde"])
def test_fixed_design_matches_engine(client: tuple, metric: str, unknown: str) -> None:
    design = dict(BINARY if metric == "binary" else MEANS)
    design.update(solve_for=unknown, n_control=1001, allocation_ratio=0.5)
    if unknown == "mde":
        design.pop("mde")
    route = "two-proportions" if metric == "binary" else "two-means"
    result = post(client, route, design)["result"]
    if metric == "binary":
        expected = (
            engine.power_two_proportions(0.1, 0.02, 1001, allocation_ratio=0.5)
            if unknown == "power"
            else engine.mde_two_proportions(0.1, 1001, allocation_ratio=0.5)
        )
    else:
        expected = (
            engine.power_two_means(0.5, 2.0, 1001, allocation_ratio=0.5)
            if unknown == "power"
            else engine.mde_two_means(2.0, 1001, allocation_ratio=0.5)
        )
    assert result["power" if unknown == "power" else "mde_absolute"] == pytest.approx(
        expected, rel=1e-10, abs=1e-12
    )
    assert result["n_treatment"] == 500.5
    assert result["assumptions"]
    assert result["formula_reference"] == "docs/statistics/power-analysis.md"


@pytest.mark.parametrize("metric", ["binary", "continuous"])
@pytest.mark.parametrize("correction", ["bonferroni", "holm"])
def test_multi_arm_and_cluster_matches_engine(client: tuple, metric: str, correction: str) -> None:
    cluster = {"mean_cluster_size": 50.0, "icc": 0.05, "cv_cluster_size": 0.5}
    design = {
        **(BINARY if metric == "binary" else MEANS),
        "metric_type": metric,
        "cluster": cluster,
    }
    ratio = engine.sqrt_m_allocation_ratio(3)
    expected = (
        engine.sample_size_multi_arm_proportions(
            0.1, 0.02, 3, correction=correction, allocation_ratio=ratio
        )
        if metric == "binary"
        else engine.sample_size_multi_arm_means(
            0.5, 2.0, 3, correction=correction, allocation_ratio=ratio
        )
    )
    expected = engine.apply_design_effect(expected, **cluster)
    result = post(
        client,
        "multi-arm",
        {"design": design, "n_treatments": 3, "correction": correction, "sqrt_m_allocation": True},
    )["result"]
    for field in (
        "n_control",
        "n_treatment",
        "n_total",
        "alpha_per_comparison",
        "design_effect",
        "clusters_control",
        "clusters_treatment",
    ):
        assert result[field] == expected.model_dump(mode="json")[field]
    assert "heuristic" in result["warnings"][-1]
    assert result["n_arms"] == 4


@pytest.mark.parametrize("metric", ["binary", "continuous"])
@pytest.mark.parametrize("kind", ["sample_size_vs_mde", "power_vs_sample_size", "power_vs_effect"])
def test_curves_preserve_order_options_and_engine_results(
    client: tuple, metric: str, kind: str
) -> None:
    route = "two-proportions" if metric == "binary" else "two-means"
    design = {
        **(BINARY if metric == "binary" else MEANS),
        "metric_type": metric,
        "sidedness": "greater",
        "allocation_ratio": 1.5,
        "solve_for": "n" if kind == "sample_size_vs_mde" else "power",
    }
    if design["solve_for"] != "n":
        design["n_control"] = 1000
    values = (
        [1500, 1000, 1500]
        if kind == "power_vs_sample_size"
        else [0.02, 0.04, 0.03]
        if metric == "binary"
        else [0.2, 0.5, 0.3]
    )
    result = post(client, "curve", {"kind": kind, "design": design, "values": values})
    assert [p["x"] for p in result["curve"]["points"]] == values
    for i, value in enumerate(values):
        point_design = {**design}
        if kind == "power_vs_sample_size":
            point_design["n_control"] = value
        else:
            point_design["mde"] = {"type": "absolute", "value": value}
        direct = post(client, route, point_design)
        assert result["calculations"][i] == direct
        key = "n_total" if kind == "sample_size_vs_mde" else "power"
        assert result["curve"]["points"][i]["y"] == direct["result"][key]


def test_duration_and_curve_match_engine(client: tuple) -> None:
    design = {"n_total": 10000, "daily_eligible_traffic": 1000.0, "exposure_fraction": 0.5}
    assert post(client, "duration", design)["result"] == engine.experiment_duration(
        10000, 1000.0, 0.5
    ).model_dump(mode="json")
    result = post(
        client,
        "curve",
        {"kind": "duration_vs_traffic", "design": design, "values": [100.0, 1000.0]},
    )
    assert result["curve"] == engine.duration_vs_traffic(10000, [100.0, 1000.0], 0.5).model_dump(
        mode="json"
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"baseline": 0},
        {"baseline": True},
        {"alpha": "0.05"},
        {"mde": {"value": -1}},
        {"mde": {"value": 0.99}},
        {"power": 1.0},
        {"allocation_ratio": 0.0},
        {"n_control": 10},
        {"solve_for": "mde"},
        {"solve_for": "power"},
        {"observed_power": 0.8},
        {"data": [1, 2]},
        {"solve_for": "power", "n_control": True},
        {"solve_for": "power", "n_control": 2.5},
        {"solve_for": "power", "n_control": 2, "allocation_ratio": 0.05},
        {"mde": {"value": 1e-9}},
    ],
)
def test_invalid_or_ambiguous_designs(client: tuple, changes: dict) -> None:
    c, headers = client
    response = c.post("/api/v1/power/two-proportions", headers=headers, json={**BINARY, **changes})
    assert response.status_code == 422, response.text
    assert response.headers["content-type"].startswith("application/problem+json")


@pytest.mark.parametrize(
    ("route", "body"),
    [
        ("two-means", {**MEANS, "equal_variances": True, "sd_treatment": 3.0}),
        ("two-means", {**MEANS, "mde": {"type": "relative", "value": 0.1}}),
        ("two-means", {**MEANS, "mde": {"value": 1e-6}}),
        ("two-means", {**MEANS, "sd_control": 0.0}),
        ("two-proportions", {"baseline": 0.5, "solve_for": "mde", "n_control": 2, "power": 0.999}),
        ("two-proportions", {"baseline": 0.5, "mde": {"value": 1e-6}}),
        ("duration", {"n_total": 10, "daily_eligible_traffic": 0.0}),
        ("duration", {"n_total": 100000000, "daily_eligible_traffic": 1e-12}),
        (
            "multi-arm",
            {"design": {**BINARY, "metric_type": "binary"}, "n_treatments": 2, "correction": "bh"},
        ),
        (
            "multi-arm",
            {
                "design": {**BINARY, "metric_type": "binary", "allocation_ratio": 2.0},
                "n_treatments": 2,
                "sqrt_m_allocation": True,
            },
        ),
        (
            "two-proportions",
            {
                **BINARY,
                "solve_for": "power",
                "n_control": 100,
                "cluster": {"mean_cluster_size": 5.0, "icc": 0.1},
            },
        ),
    ],
)
def test_limits_unreachable_and_unsupported_inputs(client: tuple, route: str, body: dict) -> None:
    c, headers = client
    assert c.post(f"/api/v1/power/{route}", headers=headers, json=body).status_code == 422


@pytest.mark.parametrize("values", [[], [0.1] * 51, [-1.0], [0.0], [1.5]])
def test_curve_point_limits(client: tuple, values: list) -> None:
    c, headers = client
    design = {**BINARY, "metric_type": "binary", "solve_for": "power", "n_control": 1000}
    response = c.post(
        "/api/v1/power/curve",
        headers=headers,
        json={"kind": "power_vs_sample_size", "design": design, "values": values},
    )
    assert response.status_code == 422


def test_warnings_power_endpoints_do_not_persist_business_data(
    client: tuple, auth: AuthService
) -> None:
    rare = post(
        client,
        "two-proportions",
        {"baseline": 0.001, "mde": {"type": "relative", "value": 2.0}, "power": 0.5, "alpha": 0.2},
    )
    assert rare["result"]["warnings"]
    fixed = post(
        client,
        "two-proportions",
        {"baseline": 0.001, "mde": {"value": 0.001}, "solve_for": "power", "n_control": 10},
    )
    assert fixed["result"]["warnings"]
    means = post(
        client,
        "two-means",
        {
            "sd_control": 1.0,
            "mde": {"value": 2.0},
            "cluster": {"mean_cluster_size": 200.0, "icc": 0.01},
        },
    )
    assert any("clusters per arm" in warning for warning in means["result"]["warnings"])
    with auth.engine.connect() as db:
        for table in (s.datasets, s.experiments, s.jobs, s.analysis_runs):
            assert db.execute(sa.select(sa.func.count()).select_from(table)).scalar_one() == 0


@pytest.mark.parametrize("variant", ["missing-cookie", "missing-csrf", "bad-origin"])
def test_anonymous_power_requires_preauth_csrf_and_origin(client: tuple, variant: str) -> None:
    c, headers = client
    headers = dict(headers)
    if variant == "missing-cookie":
        c.cookies.clear()
    elif variant == "missing-csrf":
        headers.pop("X-CSRF-Token")
    else:
        headers["Origin"] = "https://attacker.example.com"
    assert c.post("/api/v1/power/two-proportions", headers=headers, json=BINARY).status_code == 403


def test_signed_in_access_and_public_allowlist_remains_narrow(client: tuple) -> None:
    c, _ = client
    _, headers = account(c)
    assert c.post("/api/v1/power/two-proportions", headers=headers, json=BINARY).status_code == 200
    c.cookies.clear()
    headers = bootstrap(c)
    assert c.post("/api/v1/power/unknown", headers=headers, json=BINARY).status_code == 401
    assert c.post("/api/v1/auth/logout", headers=headers).status_code == 401


def test_streamed_body_limit_nonfinite_and_privacy(
    client: tuple, capsys: pytest.CaptureFixture[str]
) -> None:
    c, headers = client
    response = c.post(
        "/api/v1/power/two-means",
        headers={**headers, "Content-Type": "application/json"},
        content=iter([b" " * 16385]),
    )
    assert response.status_code == 413
    response = c.post(
        "/api/v1/power/two-proportions",
        headers={**headers, "Content-Type": "application/json"},
        content=b'{"baseline":NaN,"mde":{"value":0.02}}',
    )
    assert response.status_code == 422
    response = c.post(
        "/api/v1/power/two-means",
        headers=headers,
        json={**MEANS, "synthetic_secret": "sensitive-synthetic-value"},
    )
    assert response.status_code == 422
    assert "sensitive-synthetic-value" not in response.text
    assert "sensitive-synthetic-value" not in capsys.readouterr().out


def test_openapi_power_schema(client: tuple) -> None:
    c, _ = client
    schema = c.get("/api/v1/openapi.json").json()
    for route in ("two-proportions", "two-means", "multi-arm", "duration", "curve"):
        operation = schema["paths"][f"/api/v1/power/{route}"]["post"]
        assert operation["requestBody"]["required"] is True
        assert operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]


@pytest.mark.parametrize(
    "body",
    [
        {**BINARY, "sidedness": "less"},
        {**BINARY, "sidedness": "greater", "direction": "decrease"},
        {**BINARY, "solve_for": "power", "n_control": 1000, "power": 0.8},
    ],
)
def test_explicit_unknown_and_one_sided_consistency(client: tuple, body: dict) -> None:
    c, headers = client
    assert c.post("/api/v1/power/two-proportions", headers=headers, json=body).status_code == 422


def test_rate_limit_precedes_engine_and_allowlist_is_post_only(
    client: tuple, auth: AuthService, monkeypatch: pytest.MonkeyPatch
) -> None:
    from experimentlab_api.power import service

    c, headers = client
    original = service.calculate
    calls = []

    def counted(*args: Any, **kwargs: Any) -> Any:
        calls.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(service, "calculate", counted)
    assert c.patch("/api/v1/power/two-proportions", headers=headers, json=BINARY).status_code == 401
    # Bootstrap + PATCH consumed two requests; allow only one calculation next.
    auth.settings = auth.settings.model_copy(update={"request_ip_limit": 3})
    assert c.post("/api/v1/power/two-proportions", headers=headers, json=BINARY).status_code == 200
    response = c.post("/api/v1/power/two-proportions", headers=headers, json=BINARY)
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"
    assert calls == [True]


def test_saturated_power_and_small_sample_warnings(client: tuple) -> None:
    means = post(
        client,
        "two-means",
        {"sd_control": 1.0, "mde": {"value": 5.0}, "solve_for": "power", "n_control": 20},
    )
    assert means["result"]["power"] == 1.0
    assert means["result"]["warnings"]
    binary = post(
        client, "two-proportions", {**BINARY, "solve_for": "power", "n_control": 10000000}
    )
    assert binary["result"]["power"] == 1.0


@pytest.mark.parametrize(
    "payload",
    [
        {
            "kind": "sample_size_vs_mde",
            "design": {**BINARY, "metric_type": "binary"},
            "values": [0.02, 0.99],
        },
        {
            "kind": "power_vs_effect",
            "design": {**BINARY, "metric_type": "binary"},
            "values": [0.02],
        },
        {
            "design": {**BINARY, "metric_type": "binary", "solve_for": "power", "n_control": 100},
            "n_treatments": 3,
        },
    ],
)
def test_invalid_curve_points_and_multi_arm_modes(client: tuple, payload: dict) -> None:
    c, headers = client
    route = "curve" if "kind" in payload else "multi-arm"
    assert c.post(f"/api/v1/power/{route}", headers=headers, json=payload).status_code == 422
