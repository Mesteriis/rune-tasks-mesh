<script setup lang="ts">
import UiButton from "@ww/core/components/buttons/UiButton.vue";
import UiBadge from "@ww/core/components/display/UiBadge.vue";
import UiCard from "@ww/core/components/display/UiCard.vue";
import UiIcon from "@ww/core/components/display/UiIcon.vue";
import { computed } from "vue";

import type {
  TaskMeshColumnView,
  TaskMeshExternalLinkView,
  TaskMeshExternalProvider,
  TaskMeshProjectView,
  TaskMeshStateView,
  TaskMeshSyncPolicy,
  TaskMeshTaskStatus,
  TaskMeshTaskView,
} from "@/shared/ui/task-mesh/types";

const { selectedProject, state } = defineProps<{
  state: TaskMeshStateView;
  selectedProject: TaskMeshProjectView | null;
}>();

const emit = defineEmits<{
  addTask: [];
  dropOnColumn: [column: TaskMeshColumnView];
  endDrag: [];
  selectProject: [projectId: string];
  startDrag: [taskId: string];
  updateNewTaskTitle: [title: string];
}>();

const totalTasks = computed(() => (
  state.board?.columns.reduce((count, column) => count + column.tasks.length, 0) ?? 0
));

const externalLinkCount = computed(() => (
  state.board?.columns.reduce(
    (count, column) => count + column.tasks.reduce((taskCount, task) => taskCount + task.external_links.length, 0),
    0,
  ) ?? 0
));

const conflictCount = computed(() => (
  state.board?.columns.reduce(
    (count, column) => count + column.tasks.reduce(
      (taskCount, task) => taskCount + task.external_links.filter((link) => link.sync_state === "conflict").length,
      0,
    ),
    0,
  ) ?? 0
));

const streamStatus = computed(() => (
  state.activity.length > 0 ? "Receiving mesh signals" : "Awaiting mesh signal"
));

const selectedGroup = computed(() => (
  state.groups.find((group) => group.projects.some((project) => project.id === state.selectedProjectId)) ?? null
));

const syncStatusLabel = computed(() => {
  if (!state.syncStatus) {
    return "sync status unavailable";
  }
  if (selectedGroup.value?.type === "local") {
    return "local group, sync skipped";
  }
  return `${state.syncStatus.sync_enabled_groups} sync groups, ${state.syncStatus.conflicted_links} conflicts`;
});

const backupStatusLabel = computed(() => {
  if (state.systemStatus?.last_successful_backup_at) {
    return `last backup ${formatTime(state.systemStatus.last_successful_backup_at)}`;
  }
  if (!state.backupStatus) {
    return "backup status unavailable";
  }
  if (state.backupStatus.last_success_at) {
    return `last backup ${formatTime(state.backupStatus.last_success_at)}`;
  }
  return state.backupStatus.status ?? "backup pending";
});

const systemHealthLabel = computed(() => {
  const health = state.systemHealth;
  if (!health) {
    return "health unavailable";
  }
  return `backup ${health.backup}, sync ${health.sync}`;
});

const queueStatusLabel = computed(() => {
  const status = state.systemStatus;
  if (!status) {
    return "queues unavailable";
  }
  return `queues ${status.queue_health} s:${status.queue_depth_sync} b:${status.queue_depth_backup}`;
});

const metricsStatusLabel = computed(() => {
  const metrics = state.systemMetrics;
  if (!metrics) {
    return "metrics unavailable";
  }
  return `${metrics.tasks_count} tasks, ${metrics.events_count} events`;
});

const integrityStatusLabel = computed(() => {
  const status = state.systemStatus;
  if (!status) {
    return "integrity unavailable";
  }
  const hash = status.state_hash ? status.state_hash.slice(0, 8) : "no hash";
  const invariantCheck = status.last_invariant_check_at ? formatTime(status.last_invariant_check_at) : "not checked";
  return `mode ${status.system_mode}, drift ${status.drift_status}, invariants ${invariantCheck}, hash ${hash}`;
});

function formatTime(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    month: "short",
  }).format(new Date(value));
}

function formatStatus(status: TaskMeshTaskStatus): string {
  return status.replaceAll("_", " ");
}

function formatSyncPolicy(policy: TaskMeshSyncPolicy): string {
  return policy.replaceAll("_", " ");
}

function providerGlyph(provider: TaskMeshExternalProvider): string {
  const glyphs: Record<TaskMeshExternalProvider, string> = {
    gitea: "Gt",
    github: "Gh",
    gitlab: "Gl",
    jira: "Jr",
    teamcity: "Tc",
    telegram: "Tg",
  };
  return glyphs[provider];
}

function providerLabel(provider: TaskMeshExternalProvider): string {
  const labels: Record<TaskMeshExternalProvider, string> = {
    gitea: "Gitea",
    github: "GitHub",
    gitlab: "GitLab",
    jira: "Jira",
    teamcity: "TeamCity",
    telegram: "Telegram",
  };
  return labels[provider];
}

function linkTitle(link: TaskMeshExternalLinkView): string {
  return `${providerLabel(link.provider)} ${link.sync_state}`;
}

function syncStateClass(link: TaskMeshExternalLinkView): string {
  return `is-${link.sync_state}`;
}

function columnToneClass(index: number): string {
  return ["inbox", "active", "blocked", "done"][index % 4] ?? "active";
}

function statusToneClass(status: TaskMeshTaskStatus): string {
  return `is-${status.replaceAll("_", "-")}`;
}

function syncBadgeVariant(task: TaskMeshTaskView): "brand" | "neutral" | "success" | "warning" | "danger" {
  if (task.external_links.some((link) => link.sync_state === "conflict")) {
    return "warning";
  }
  if (task.external_links.some((link) => link.sync_state === "error")) {
    return "danger";
  }
  if (task.sync_policy === "bidirectional") {
    return "brand";
  }
  if (task.status === "done") {
    return "success";
  }
  return "neutral";
}

function statusDotClass(status: "ok" | "degraded" | "failed" | undefined): Record<string, boolean> {
  return {
    "is-danger": status === "failed",
    "is-warning": status === "degraded",
  };
}

function taskAuraClass(task: TaskMeshTaskView): string {
  if (task.external_links.some((link) => link.sync_state === "conflict")) {
    return "task-mesh-card--conflict";
  }
  if (task.external_links.some((link) => link.sync_state === "error")) {
    return "task-mesh-card--error";
  }
  if (task.status === "blocked") {
    return "task-mesh-card--blocked";
  }
  if (task.sync_policy === "bidirectional") {
    return "task-mesh-card--bidirectional";
  }
  if (task.status === "done") {
    return "task-mesh-card--done";
  }
  return "task-mesh-card--local";
}

function isRecentTask(taskId: string): boolean {
  return state.recentTaskIds.includes(taskId);
}

function isColumnDragTarget(column: TaskMeshColumnView): boolean {
  return Boolean(state.draggedTaskId && state.draggedTaskId !== column.id);
}

function isColumnPulsing(column: TaskMeshColumnView): boolean {
  return state.dropPulseColumnId === column.id;
}

function onProjectSelect(event: Event): void {
  const target = event.target;
  if (target instanceof HTMLSelectElement) {
    emit("selectProject", target.value);
  }
}

function onTaskTitleInput(event: Event): void {
  const target = event.target;
  if (target instanceof HTMLInputElement) {
    emit("updateNewTaskTitle", target.value);
  }
}
</script>

<template>
  <section
    class="ui-dashboard-layout task-mesh-control-plane"
    data-ui-region="shell"
  >
    <aside
      class="ui-dashboard-layout__aside task-mesh-side"
      data-ui-region="aside"
    >
      <div
        class="ui-dashboard-layout__aside-header"
        data-ui-slot="aside-header"
      >
        <div class="task-mesh-brand">
          <span
            class="task-mesh-brand__mark"
            aria-hidden="true"
          >
            <span class="task-mesh-brand__mark-core">R</span>
          </span>
          <div>
            <p class="task-mesh-brand__name">
              Runa Task Mesh
            </p>
            <p class="task-mesh-brand__meta">
              Belovodye control plane
            </p>
          </div>
        </div>
      </div>

      <div
        class="ui-dashboard-layout__aside-content task-mesh-side__content"
        data-ui-region="aside-content"
        data-ui-scroll="true"
        data-ui-slot="aside-content"
        role="region"
        aria-label="Mesh telemetry and event activity"
        tabindex="0"
      >
        <section class="task-mesh-side-section task-mesh-side-section--telemetry">
          <div class="task-mesh-section-heading">
            <span>Mesh telemetry</span>
            <UiBadge variant="brand">
              live
            </UiBadge>
          </div>
          <div
            class="task-mesh-metrics"
            aria-label="Workspace telemetry"
          >
            <div class="task-mesh-metric">
              <span class="task-mesh-metric__value">{{ totalTasks }}</span>
              <span class="task-mesh-metric__label">signals</span>
            </div>
            <div class="task-mesh-metric">
              <span class="task-mesh-metric__value">{{ externalLinkCount }}</span>
              <span class="task-mesh-metric__label">links</span>
            </div>
            <div class="task-mesh-metric task-mesh-metric--warning">
              <span class="task-mesh-metric__value">{{ conflictCount }}</span>
              <span class="task-mesh-metric__label">conflicts</span>
            </div>
          </div>
          <div
            class="task-mesh-ops-status"
            aria-label="Backup and sync status"
          >
            <span>
              <span
                class="task-mesh-ops-status__dot"
                :class="statusDotClass(state.systemHealth?.backup)"
                aria-hidden="true"
              />
              {{ backupStatusLabel }}
            </span>
            <span>
              <span
                class="task-mesh-ops-status__dot"
                :class="{ 'is-warning': (state.syncStatus?.conflicted_links ?? 0) > 0 }"
                aria-hidden="true"
              />
              {{ syncStatusLabel }}
            </span>
            <span>
              <span
                class="task-mesh-ops-status__dot"
                :class="statusDotClass(state.systemHealth?.sync)"
                aria-hidden="true"
              />
              {{ systemHealthLabel }}
            </span>
            <span>
              <span
                class="task-mesh-ops-status__dot"
                :class="statusDotClass(state.systemStatus?.queue_health)"
                aria-hidden="true"
              />
              {{ queueStatusLabel }}
            </span>
            <span>
              <span
                class="task-mesh-ops-status__dot"
                aria-hidden="true"
              />
              {{ metricsStatusLabel }}
            </span>
            <span>
              <span
                class="task-mesh-ops-status__dot"
                :class="{
                  'is-danger': state.systemStatus?.drift_status === 'drift_detected',
                  'is-warning': state.systemStatus?.system_mode === 'degraded',
                }"
                aria-hidden="true"
              />
              {{ integrityStatusLabel }}
            </span>
          </div>
        </section>

        <section class="task-mesh-side-section task-mesh-side-section--stream">
          <div class="task-mesh-section-heading">
            <span>Activity stream</span>
            <UiBadge variant="neutral">
              {{ state.activity.length }}
            </UiBadge>
          </div>
          <ol
            class="task-mesh-activity"
            aria-label="Realtime task and sync events"
          >
            <li
              v-for="item in state.activity"
              :key="item.id"
              class="task-mesh-activity__item"
            >
              <span
                class="task-mesh-activity__node"
                aria-hidden="true"
              />
              <span class="task-mesh-activity__time">{{ formatTime(item.occurredAt) }}</span>
              <span class="task-mesh-activity__label">{{ item.label }}</span>
              <span class="task-mesh-activity__detail">{{ item.detail }}</span>
            </li>
            <li
              v-if="state.activity.length === 0"
              class="task-mesh-activity__empty"
            >
              <span
                class="task-mesh-activity__node"
                aria-hidden="true"
              />
              Waiting for task, sync, integration or MCP events.
            </li>
          </ol>
        </section>
      </div>

      <div
        class="ui-dashboard-layout__aside-actions task-mesh-side__actions"
        data-ui-slot="aside-actions"
      >
        <UiBadge variant="success">
          Local source of truth
        </UiBadge>
        <span class="task-mesh-stream-state">
          <span
            class="task-mesh-stream-state__dot"
            aria-hidden="true"
          />
          {{ streamStatus }}
        </span>
      </div>
    </aside>

    <section
      class="ui-dashboard-layout__main task-mesh-main"
      data-ui-region="main"
    >
      <header
        class="ui-dashboard-layout__header task-mesh-topbar"
        data-ui-region="header"
      >
        <div
          class="ui-dashboard-layout__header-content"
          data-ui-slot="header"
        >
          <div class="task-mesh-header">
            <div class="task-mesh-header__copy">
              <p class="task-mesh-kicker">
                Task orchestration mesh
              </p>
              <h1>{{ selectedProject?.name ?? "Workspace" }}</h1>
              <p class="task-mesh-header__subline">
                Local-first task flows with external systems bound as signal adapters.
              </p>
            </div>
            <form
              class="task-mesh-create"
              @submit.prevent="emit('addTask')"
            >
              <input
                :value="state.newTaskTitle"
                class="task-mesh-input"
                type="text"
                name="title"
                placeholder="Capture new signal"
                autocomplete="off"
                @input="onTaskTitleInput"
              >
              <UiButton
                appearance="solid"
                tone="brand"
                size="sm"
                type="submit"
                effect="border-flow"
                :loading="state.saving"
                :disabled="state.saving"
              >
                <template #leftIcon>
                  <UiIcon name="plus" />
                </template>
                Create
              </UiButton>
            </form>
          </div>
        </div>

        <div
          class="ui-dashboard-layout__header-actions task-mesh-header-actions"
          data-ui-slot="header-actions"
        >
          <label
            class="task-mesh-label"
            for="project-select"
          >
            Project
          </label>
          <select
            id="project-select"
            class="task-mesh-select"
            :value="state.selectedProjectId"
            @change="onProjectSelect"
          >
            <option
              v-for="project in state.projects"
              :key="project.id"
              :value="project.id"
            >
              {{ project.name }}
            </option>
          </select>
        </div>
      </header>

      <section
        class="ui-dashboard-layout__content task-mesh-content"
        data-ui-region="content"
        data-ui-scroll="true"
        role="region"
        aria-label="Task flow board"
        tabindex="0"
      >
        <section
          v-if="state.error"
          class="task-mesh-alert"
          role="alert"
        >
          <UiIcon
            name="warning"
            aria-hidden="true"
          />
          {{ state.error }}
        </section>

        <section
          v-if="state.loading"
          class="task-mesh-loading"
          aria-live="polite"
        >
          <span
            class="task-mesh-loading__glyph"
            aria-hidden="true"
          />
          Aligning local flow state...
        </section>

        <template v-else-if="state.board">
          <section
            class="task-mesh-flow"
            aria-label="Task flow topology"
          >
            <div
              class="task-mesh-flow__rail"
              aria-hidden="true"
            />
            <article
              v-for="(column, index) in state.board.columns"
              :key="column.id"
              class="task-mesh-flow-node"
              :class="`task-mesh-flow-node--${columnToneClass(index)}`"
            >
              <span
                class="task-mesh-flow-node__pulse"
                aria-hidden="true"
              />
              <span class="task-mesh-flow-node__count">{{ column.tasks.length }}</span>
              <span class="task-mesh-flow-node__label">{{ column.name }}</span>
            </article>
          </section>

          <section
            class="task-mesh-board"
            aria-label="Kanban task energy channels"
          >
            <section
              v-for="(column, index) in state.board.columns"
              :key="column.id"
              class="task-mesh-column"
              :class="[
                `task-mesh-column--${columnToneClass(index)}`,
                {
                  'is-drag-target': isColumnDragTarget(column),
                  'is-pulsing': isColumnPulsing(column),
                },
              ]"
              @dragover.prevent
              @drop.prevent="emit('dropOnColumn', column)"
            >
              <header class="task-mesh-column__header">
                <span
                  class="task-mesh-column__glyph"
                  aria-hidden="true"
                />
                <span class="task-mesh-column__title">{{ column.name }}</span>
                <UiBadge variant="neutral">
                  {{ column.tasks.length }}
                </UiBadge>
              </header>

              <div class="task-mesh-column__tasks">
                <UiCard
                  v-for="task in column.tasks"
                  :key="task.id"
                  class="task-mesh-card"
                  :class="[
                    taskAuraClass(task),
                    statusToneClass(task.status),
                    { 'is-recent': isRecentTask(task.id) },
                  ]"
                  draggable="true"
                  @dragstart="emit('startDrag', task.id)"
                  @dragend="emit('endDrag')"
                >
                  <template #header>
                    <div class="task-mesh-card__header">
                      <span class="task-mesh-card__title">{{ task.title }}</span>
                      <UiBadge :variant="syncBadgeVariant(task)">
                        {{ formatSyncPolicy(task.sync_policy) }}
                      </UiBadge>
                    </div>
                  </template>

                  <p
                    v-if="task.description"
                    class="task-mesh-card__description"
                  >
                    {{ task.description }}
                  </p>
                  <p
                    v-else
                    class="task-mesh-card__description task-mesh-card__description--empty"
                  >
                    No description captured.
                  </p>

                  <div class="task-mesh-card__integration-row">
                    <div
                      v-if="task.external_links.length > 0"
                      class="task-mesh-provider-stack"
                      aria-label="External provider links"
                    >
                      <span
                        v-for="link in task.external_links"
                        :key="link.id"
                        class="task-mesh-provider"
                        :class="[syncStateClass(link), `is-${link.provider}`]"
                        :title="linkTitle(link)"
                      >
                        {{ providerGlyph(link.provider) }}
                      </span>
                    </div>
                    <span
                      v-else
                      class="task-mesh-local-signal"
                    >
                      local
                    </span>

                    <span class="task-mesh-sync-state">
                      <span
                        class="task-mesh-sync-state__dot"
                        aria-hidden="true"
                      />
                      {{ task.external_links.some((link) => link.sync_state === "conflict") ? "conflict" : "stable" }}
                    </span>
                  </div>

                  <div class="task-mesh-card__meta">
                    <span>{{ formatStatus(task.status) }}</span>
                    <span>{{ formatDateTime(task.updated_at) }}</span>
                  </div>
                </UiCard>

                <div
                  v-if="column.tasks.length === 0"
                  class="task-mesh-column__empty"
                >
                  This channel is quiet.
                </div>
              </div>
            </section>
          </section>
        </template>
      </section>
    </section>
  </section>
</template>
