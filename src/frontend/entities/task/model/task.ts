export type TaskStatus = "todo" | "in_progress" | "blocked" | "done" | "archived";
export type SyncPolicy = "manual" | "read_only" | "bidirectional";
export type SyncState = "ok" | "conflict" | "error";
export type ExternalProvider = "jira" | "github" | "gitlab" | "gitea" | "teamcity" | "telegram";

export interface ExternalLinkRead {
  id: string;
  task_id: string;
  provider: ExternalProvider;
  external_id: string;
  external_url: string;
  last_sync_at: string | null;
  sync_state: SyncState;
  external_snapshot: Record<string, unknown>;
}

export interface TaskRead {
  id: string;
  project_id: string;
  title: string;
  description: string;
  status: TaskStatus;
  column_id: string;
  created_at: string;
  updated_at: string;
  sync_policy: SyncPolicy;
  entity_version: number;
  external_links: readonly ExternalLinkRead[];
}

export interface TaskColumnRead {
  id: string;
  project_id: string;
  name: string;
  order: number;
}

export interface KanbanColumnRead extends TaskColumnRead {
  tasks: readonly TaskRead[];
}

export interface KanbanBoardRead {
  project_id: string;
  project_name: string;
  columns: readonly KanbanColumnRead[];
}

export interface TaskCreate {
  project_id: string;
  title: string;
  description: string;
  status: TaskStatus;
  column_id: string | null;
  sync_policy: SyncPolicy;
}

export interface TaskMove {
  column_id: string;
  status: TaskStatus | null;
}

export interface TaskColumnCreate {
  project_id: string;
  name: string;
  order: number;
}
