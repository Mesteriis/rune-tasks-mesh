export type BackupRunStatus = "running" | "completed" | "failed" | "corrupted";

export interface BackupRunRead {
  id: string;
  status: BackupRunStatus;
  content_hash: string;
  backup_path: string;
  committed: boolean;
  commit_sha: string | null;
  started_at: string;
  completed_at: string | null;
  error: string | null;
}

export interface BackupStatusRead {
  last_run: BackupRunRead | null;
  status: BackupRunStatus | null;
  last_backup_at: string | null;
  last_success_at: string | null;
  last_error: string | null;
}

export interface SyncStatusRead {
  local_groups: number;
  external_groups: number;
  sync_enabled_groups: number;
  external_links: number;
  conflicted_links: number;
}

export type SystemComponentStatus = "ok" | "degraded" | "failed";
export type SystemMode = "normal" | "degraded" | "recovery" | "restore";
export type DriftStatus = "ok" | "drift_detected" | "unknown";

export interface SystemStatusRead {
  last_backup_at: string | null;
  last_sync_at: string | null;
  last_successful_backup_at: string | null;
  last_failed_backup_at: string | null;
  failed_jobs_count: number;
  queue_depth_sync: number;
  queue_depth_backup: number;
  state_hash: string | null;
  last_invariant_check_at: string | null;
  drift_status: DriftStatus;
  queue_health: SystemComponentStatus;
  system_mode: SystemMode;
}

export interface SystemHealthRead {
  status: "ok" | "error";
  service: string;
  backup: SystemComponentStatus;
  sync: SystemComponentStatus;
  adapters: Record<string, SystemComponentStatus>;
}

export interface SystemMetricsRead {
  sync_duration: number | null;
  backup_duration: number | null;
  tasks_count: number;
  events_count: number;
}
