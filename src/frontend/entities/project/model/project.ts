export interface ProjectRead {
  id: string;
  group_id: string;
  name: string;
  external_id: string | null;
  sync_enabled: boolean;
}

export type ProjectGroupType = "external" | "local";

export interface ProjectGroupRead {
  id: string;
  name: string;
  provider: string | null;
  type: ProjectGroupType;
  sync_enabled: boolean;
  config: Record<string, unknown>;
  projects: readonly ProjectRead[];
}

export interface ProjectGroupsRead {
  groups: readonly ProjectGroupRead[];
}

export interface ProjectCreate {
  group_id: string;
  name: string;
  external_id?: string | null;
  sync_enabled?: boolean;
}

export interface ProjectGroupCreate {
  name: string;
  provider?: string | null;
  type?: ProjectGroupType;
  sync_enabled?: boolean;
  config?: Record<string, unknown>;
}
