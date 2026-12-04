"""Bounded prospective power routes; numerical calls stay in the service."""

from fastapi import APIRouter
from starlette.types import ASGIApp

from experimentlab_api.body_limits import JsonBodyLimitMiddleware
from experimentlab_api.power import service
from experimentlab_api.power.models import (
    Calculation,
    Curve,
    CurveCalculation,
    Duration,
    Means,
    MultiArm,
    Proportions,
)
from experimentlab_api.power.policy import POWER_PATHS

router = APIRouter(prefix="/api/v1/power", tags=["power"])


@router.post("/two-proportions", response_model=Calculation)
def proportions(data: Proportions) -> Calculation:
    return service.calculate(data)


@router.post("/two-means", response_model=Calculation)
def means(data: Means) -> Calculation:
    return service.calculate(data)


@router.post("/multi-arm", response_model=Calculation)
def multi_arm(data: MultiArm) -> Calculation:
    return service.multi_arm(data)


@router.post("/duration", response_model=Calculation)
def duration(data: Duration) -> Calculation:
    return service.duration(data)


@router.post("/curve", response_model=CurveCalculation)
def curve(data: Curve) -> CurveCalculation:
    return service.curve(data)


class PowerBodyLimitMiddleware(JsonBodyLimitMiddleware):
    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app, lambda path: path in POWER_PATHS)
