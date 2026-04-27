import type {
  KanbanBoardRead,
  TaskColumnCreate,
  TaskColumnRead,
  TaskCreate,
  TaskMove,
  TaskRead,
} from "@/entities/task/model/task";
import { httpClient } from "@/shared/api";

export async function readKanbanBoard(projectId: string): Promise<KanbanBoardRead> {
  const response = await httpClient.requestJson<KanbanBoardRead>(`/api/v1/tasks/board/${projectId}`);
  if (!response.ok) {
    throw new Error(response.error.message);
  }
  return response.data;
}

export async function createTaskColumn(payload: TaskColumnCreate): Promise<TaskColumnRead> {
  const response = await httpClient.requestJson<TaskColumnRead>("/api/v1/tasks/columns", {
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

export async function createTask(payload: TaskCreate): Promise<TaskRead> {
  const response = await httpClient.requestJson<TaskRead>("/api/v1/tasks", {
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

export async function moveTask(taskId: string, payload: TaskMove): Promise<TaskRead> {
  const response = await httpClient.requestJson<TaskRead>(`/api/v1/tasks/${taskId}/move`, {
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
