import { type ApiResponse, httpClient, readHealth, type SystemHealthRead } from "@/shared/api";

export function getSystemHealth(): Promise<ApiResponse<SystemHealthRead>> {
  return readHealth(httpClient);
}
