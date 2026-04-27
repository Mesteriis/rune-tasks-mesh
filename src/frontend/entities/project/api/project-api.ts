import type {
  ProjectCreate,
  ProjectGroupCreate,
  ProjectGroupRead,
  ProjectGroupsRead,
  ProjectRead,
} from "@/entities/project/model/project";
import { httpClient } from "@/shared/api";

export async function listProjectGroups(): Promise<ProjectGroupsRead> {
  const response = await httpClient.requestJson<ProjectGroupsRead>("/api/v1/projects/groups");
  if (!response.ok) {
    throw new Error(response.error.message);
  }
  return response.data;
}

export async function createProjectGroup(payload: ProjectGroupCreate): Promise<ProjectGroupRead> {
  const response = await httpClient.requestJson<ProjectGroupRead>("/api/v1/projects/groups", {
    method: "POST",
    body: JSON.stringify(payload),
    headers: {
      "Content-Type": "application/json",
    },
  });
  if (!response.ok) {
    throw new Error(response.error.message);
  }
  return response.data;
}

export async function createProject(payload: ProjectCreate): Promise<ProjectRead> {
  const response = await httpClient.requestJson<ProjectRead>("/api/v1/projects", {
    method: "POST",
    body: JSON.stringify(payload),
    headers: {
      "Content-Type": "application/json",
    },
  });
  if (!response.ok) {
    throw new Error(response.error.message);
  }
  return response.data;
}
