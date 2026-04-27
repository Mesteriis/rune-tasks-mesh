// AUTO-GENERATED FROM specs/openapi/platform.openapi.yaml.
// DO NOT EDIT MANUALLY.

import type { HttpClient } from "@/shared/api/http-client";
import type { ApiResponse } from "@/shared/api/types";

export interface LivenessProbe {
  status: "ok";
  service: string;
}

export interface DependencyProbe {
  name: string;
  status: "ok" | "error";
  detail?: string | null;
}

export interface ReadinessProbe {
  status: "ok" | "error";
  service: string;
  checks: readonly DependencyProbe[];
}

export interface SystemHealthRead {
  status: "ok" | "error";
  service: string;
  checks: readonly DependencyProbe[];
  backup: "ok" | "degraded" | "failed";
  sync: "ok" | "degraded" | "failed";
  adapters: Record<string, unknown>;
}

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
  drift_status: "ok" | "drift_detected" | "unknown";
  queue_health: "ok" | "degraded" | "failed";
  system_mode: "normal" | "degraded" | "recovery" | "restore";
}

export interface SystemMetricsRead {
  sync_duration: number | null;
  backup_duration: number | null;
  tasks_count: number;
  events_count: number;
}

export interface DeadLetterJobRead {
  job_id: string;
  queue_name: string;
  job_type: string;
  attempts: number;
  max_attempts: number;
  last_error: string | null;
  payload: Record<string, unknown>;
  updated_at: string;
}

export interface DeadLetterJobsRead {
  jobs: readonly DeadLetterJobRead[];
}

export const platformApiPaths = Object.freeze({
  readLiveness: "/api/v1/system/livez",
  readReadiness: "/api/v1/system/readyz",
  readHealth: "/api/v1/system/health",
  readSystemStatus: "/api/v1/system/status",
  readSystemMetrics: "/api/v1/system/metrics",
  readDeadLetterJobs: "/api/v1/system/jobs/dead-letter",
});

export function readLiveness(client: HttpClient): Promise<ApiResponse<LivenessProbe>> {
  return client.requestJson<LivenessProbe>(platformApiPaths.readLiveness);
}

export function readReadiness(client: HttpClient): Promise<ApiResponse<ReadinessProbe>> {
  return client.requestJson<ReadinessProbe>(platformApiPaths.readReadiness);
}

export function readHealth(client: HttpClient): Promise<ApiResponse<SystemHealthRead>> {
  return client.requestJson<SystemHealthRead>(platformApiPaths.readHealth);
}

export function readSystemStatus(client: HttpClient): Promise<ApiResponse<SystemStatusRead>> {
  return client.requestJson<SystemStatusRead>(platformApiPaths.readSystemStatus);
}

export function readSystemMetrics(client: HttpClient): Promise<ApiResponse<SystemMetricsRead>> {
  return client.requestJson<SystemMetricsRead>(platformApiPaths.readSystemMetrics);
}

export function readDeadLetterJobs(client: HttpClient): Promise<ApiResponse<DeadLetterJobsRead>> {
  return client.requestJson<DeadLetterJobsRead>(platformApiPaths.readDeadLetterJobs);
}
