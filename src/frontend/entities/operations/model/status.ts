export type BackupRunStatus = "running" | "completed" | "failed";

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
