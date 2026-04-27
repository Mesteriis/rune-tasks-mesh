import type {
  BackupStatusRead,
  SyncStatusRead,
} from "@/entities/operations/model/status";
import { httpClient } from "@/shared/api";

export async function readBackupStatus(): Promise<BackupStatusRead> {
  const response = await httpClient.requestJson<BackupStatusRead>("/api/v1/backup/status");
  if (!response.ok) {
    throw new Error(response.error.message);
  }
  return response.data;
}

export async function readSyncStatus(): Promise<SyncStatusRead> {
  const response = await httpClient.requestJson<SyncStatusRead>("/api/v1/sync/status");
  if (!response.ok) {
    throw new Error(response.error.message);
  }
  return response.data;
}
