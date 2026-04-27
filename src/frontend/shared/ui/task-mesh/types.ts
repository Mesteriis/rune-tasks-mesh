export type TaskMeshExternalProvider = "jira" | "github" | "gitlab" | "gitea" | "teamcity" | "telegram";
export type TaskMeshSyncPolicy = "manual" | "read_only" | "bidirectional";
export type TaskMeshSyncState = "ok" | "conflict" | "error";
export type TaskMeshTaskStatus = "todo" | "in_progress" | "blocked" | "done" | "archived";
export type TaskMeshGroupType = "external" | "local";
export type TaskMeshBackupRunStatus = "running" | "completed" | "failed" | "corrupted";
export type TaskMeshSystemComponentStatus = "ok" | "degraded" | "failed";
export type TaskMeshSystemMode = "normal" | "degraded" | "recovery" | "restore";
export type TaskMeshDriftStatus = "ok" | "drift_detected" | "unknown";

export interface TaskMeshProjectView {
  id: string;
  group_id: string;
  name: string;
  external_id: string | null;
  sync_enabled: boolean;
}

export interface TaskMeshProjectGroupView {
  id: string;
  name: string;
  provider: string | null;
  type: TaskMeshGroupType;
  sync_enabled: boolean;
  config: Record<string, unknown>;
  projects: readonly TaskMeshProjectView[];
}

export interface TaskMeshExternalLinkView {
  id: string;
  task_id: string;
  provider: TaskMeshExternalProvider;
  external_id: string;
  external_url: string;
  last_sync_at: string | null;
  sync_state: TaskMeshSyncState;
  external_snapshot: Record<string, unknown>;
}

export interface TaskMeshTaskView {
  id: string;
  project_id: string;
  title: string;
  description: string;
  status: TaskMeshTaskStatus;
  column_id: string;
  created_at: string;
  updated_at: string;
  sync_policy: TaskMeshSyncPolicy;
  entity_version: number;
  external_links: readonly TaskMeshExternalLinkView[];
}

export interface TaskMeshColumnView {
  id: string;
  project_id: string;
  name: string;
  order: number;
  tasks: readonly TaskMeshTaskView[];
}

export interface TaskMeshBoardView {
  project_id: string;
  project_name: string;
  columns: readonly TaskMeshColumnView[];
}

export interface TaskMeshBackupStatusView {
  status: TaskMeshBackupRunStatus | null;
  last_backup_at: string | null;
  last_success_at: string | null;
  last_error: string | null;
}

export interface TaskMeshSyncStatusView {
  local_groups: number;
  external_groups: number;
  sync_enabled_groups: number;
  external_links: number;
  conflicted_links: number;
}

export interface TaskMeshSystemStatusView {
  last_backup_at: string | null;
  last_sync_at: string | null;
  last_successful_backup_at: string | null;
  last_failed_backup_at: string | null;
  failed_jobs_count: number;
  queue_depth_sync: number;
  queue_depth_backup: number;
  state_hash: string | null;
  last_invariant_check_at: string | null;
  drift_status: TaskMeshDriftStatus;
  queue_health: TaskMeshSystemComponentStatus;
  system_mode: TaskMeshSystemMode;
}

export interface TaskMeshSystemHealthView {
  status: "ok" | "error";
  service: string;
  backup: TaskMeshSystemComponentStatus;
  sync: TaskMeshSystemComponentStatus;
  adapters: Record<string, TaskMeshSystemComponentStatus>;
}

export interface TaskMeshSystemMetricsView {
  sync_duration: number | null;
  backup_duration: number | null;
  tasks_count: number;
  events_count: number;
}

export interface TaskMeshActivityView {
  id: string;
  label: string;
  detail: string;
  occurredAt: string;
}

export interface TaskMeshStateView {
  groups: readonly TaskMeshProjectGroupView[];
  projects: readonly TaskMeshProjectView[];
  selectedProjectId: string;
  board: TaskMeshBoardView | null;
  loading: boolean;
  saving: boolean;
  error: string;
  newTaskTitle: string;
  draggedTaskId: string;
  dropPulseColumnId: string;
  recentTaskIds: readonly string[];
  backupStatus: TaskMeshBackupStatusView | null;
  syncStatus: TaskMeshSyncStatusView | null;
  systemStatus: TaskMeshSystemStatusView | null;
  systemHealth: TaskMeshSystemHealthView | null;
  systemMetrics: TaskMeshSystemMetricsView | null;
  activity: readonly TaskMeshActivityView[];
}
