from apps.backup.api import router as backup_router
from apps.integrations.api import router as integrations_router
from apps.projects.api import router as projects_router
from apps.sync.api import router as sync_router
from apps.system.api import router as system_router
from apps.tasks.api import router as tasks_router
from fastapi import APIRouter

from api.jobs_router import router as jobs_router


def build_router() -> APIRouter:
    router = APIRouter()
    v1_router = APIRouter(prefix="/v1")
    v1_router.include_router(backup_router)
    v1_router.include_router(integrations_router)
    v1_router.include_router(jobs_router)
    v1_router.include_router(projects_router)
    v1_router.include_router(sync_router)
    v1_router.include_router(system_router)
    v1_router.include_router(tasks_router)
    router.include_router(v1_router)
    return router


api_router = build_router()
