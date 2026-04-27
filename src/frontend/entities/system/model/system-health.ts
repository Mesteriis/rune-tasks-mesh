import type { SystemHealthRead } from "@/shared/api";

export type { DependencyProbe, ReadinessProbe, SystemHealthRead } from "@/shared/api";

export type SystemHealthStatus = SystemHealthRead["status"];
