from fastapi import APIRouter

from apps.backup.api.deps import BackupQueryServiceDep
from apps.backup.contracts import BackupStatusRead

router = APIRouter(prefix="/backup")


@router.get("/status", response_model=BackupStatusRead, tags=["backup:read"])
async def read_backup_status(query_service: BackupQueryServiceDep) -> BackupStatusRead:
    return await query_service.read_status()


__all__ = ["router"]
