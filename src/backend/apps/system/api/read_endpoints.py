from typing import Any

from fastapi import APIRouter, Response, status

from apps.system.api.deps import SystemStatusServiceDep
from apps.system.api.errors import system_error_responses
from apps.system.contracts.health import (
    DeadLetterJobsRead,
    LivenessProbe,
    ReadinessProbe,
    SystemHealthRead,
    SystemMetricsRead,
    SystemStatusRead,
)

router = APIRouter(tags=["system:read"])
_READINESS_UNAVAILABLE_RESPONSE: dict[int | str, dict[str, Any]] = {
    status.HTTP_503_SERVICE_UNAVAILABLE: {
        "model": ReadinessProbe,
        "description": "One or more dependency checks failed.",
    }
}
_HEALTH_UNAVAILABLE_RESPONSE: dict[int | str, dict[str, Any]] = {
    status.HTTP_503_SERVICE_UNAVAILABLE: {
        "model": SystemHealthRead,
        "description": "One or more dependency checks failed.",
    }
}


@router.get("/livez", response_model=LivenessProbe, responses=system_error_responses(500))
async def read_liveness(service: SystemStatusServiceDep) -> LivenessProbe:
    return await service.get_liveness()


@router.get(
    "/readyz",
    response_model=ReadinessProbe,
    responses={**system_error_responses(500), **_READINESS_UNAVAILABLE_RESPONSE},
)
async def read_readiness(response: Response, service: SystemStatusServiceDep) -> ReadinessProbe:
    readiness = await service.get_readiness()
    if readiness.status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return readiness


@router.get(
    "/health",
    response_model=SystemHealthRead,
    responses={**system_error_responses(500), **_HEALTH_UNAVAILABLE_RESPONSE},
)
async def read_health(response: Response, service: SystemStatusServiceDep) -> SystemHealthRead:
    health = await service.get_system_health()
    if health.status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return health


@router.get("/status", response_model=SystemStatusRead, responses=system_error_responses(500))
async def read_system_status(service: SystemStatusServiceDep) -> SystemStatusRead:
    return await service.get_system_status()


@router.get("/metrics", response_model=SystemMetricsRead, responses=system_error_responses(500))
async def read_system_metrics(service: SystemStatusServiceDep) -> SystemMetricsRead:
    return await service.get_system_metrics()


@router.get("/jobs/dead-letter", response_model=DeadLetterJobsRead, responses=system_error_responses(500))
async def read_dead_letter_jobs(service: SystemStatusServiceDep) -> DeadLetterJobsRead:
    return await service.list_dead_letter_jobs()
