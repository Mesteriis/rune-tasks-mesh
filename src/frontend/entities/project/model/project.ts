export interface ProjectRead {
  id: string;
  group_id: string;
  name: string;
}

export interface ProjectGroupRead {
  id: string;
  name: string;
  projects: readonly ProjectRead[];
}

export interface ProjectGroupsRead {
  groups: readonly ProjectGroupRead[];
}

export interface ProjectCreate {
  group_id: string;
  name: string;
}

export interface ProjectGroupCreate {
  name: string;
}
