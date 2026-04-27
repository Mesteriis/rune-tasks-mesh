import type {
  BackupStatusRead,
  SyncStatusRead,
  SystemHealthRead,
  SystemMetricsRead,
  SystemStatusRead,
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

export async function readSystemStatus(): Promise<SystemStatusRead> {
  const response = await httpClient.requestJson<SystemStatusRead>("/api/v1/system/status");
  if (!response.ok) {
    throw new Error(response.error.message);
  }
  return response.data;
}

export async function readSystemHealth(): Promise<SystemHealthRead> {
  const response = await httpClient.requestJson<SystemHealthRead>("/api/v1/system/health");
  if (!response.ok) {
    throw new Error(response.error.message);
  }
  return response.data;
}

export async function readSystemMetrics(): Promise<SystemMetricsRead> {
  const response = await httpClient.requestJson<SystemMetricsRead>("/api/v1/system/metrics");
  if (!response.ok) {
    throw new Error(response.error.message);
  }
  return response.data;
}
