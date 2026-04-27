from fastapi import APIRouter

from apps.backup.api.deps import BackupQueryServiceDep, BackupRestoreServiceDep
from apps.backup.contracts import BackupStatusRead, RestoreResultRead

router = APIRouter(prefix="/backup")


@router.get("/status", response_model=BackupStatusRead, tags=["backup:read"])
async def read_backup_status(query_service: BackupQueryServiceDep) -> BackupStatusRead:
    return await query_service.read_status()


@router.post("/restore/latest", response_model=RestoreResultRead, tags=["backup:write"])
async def restore_latest_backup(restore_service: BackupRestoreServiceDep) -> RestoreResultRead:
    return await restore_service.restore_latest_snapshot()


__all__ = ["router"]
