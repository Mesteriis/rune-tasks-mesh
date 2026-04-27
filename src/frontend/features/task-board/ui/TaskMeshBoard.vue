<script setup lang="ts">
import UiButton from "@ww/core/components/buttons/UiButton.vue";
import UiBadge from "@ww/core/components/display/UiBadge.vue";
import UiCard from "@ww/core/components/display/UiCard.vue";
import UiIcon from "@ww/core/components/display/UiIcon.vue";
import {
  computed,
  onMounted,
} from "vue";

import type {
  ExternalLinkRead,
  ExternalProvider,
  KanbanColumnRead,
  TaskRead,
  TaskStatus,
} from "@/entities/task";
import { useTaskBoard } from "@/features/task-board/model/useTaskBoard";
import { trackPageMountComplete } from "@/shared/observability";

const {
  state,
  selectedProject,
  initialize,
  selectProject,
  addTask,
  startDrag,
  endDrag,
  dropOnColumn,
} = useTaskBoard();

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

onMounted(() => {
  void initialize().then(() => {
    trackPageMountComplete("task-mesh", {
      route: "home",
    });
  });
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

function formatStatus(status: TaskStatus): string {
  return status.replaceAll("_", " ");
}

function formatSyncPolicy(policy: TaskRead["sync_policy"]): string {
  return policy.replaceAll("_", " ");
}

function providerGlyph(provider: ExternalProvider): string {
  const glyphs: Record<ExternalProvider, string> = {
    gitea: "Gt",
    github: "Gh",
    gitlab: "Gl",
    jira: "Jr",
    teamcity: "Tc",
    telegram: "Tg",
  };
  return glyphs[provider];
}

function providerLabel(provider: ExternalProvider): string {
  const labels: Record<ExternalProvider, string> = {
    gitea: "Gitea",
    github: "GitHub",
    gitlab: "GitLab",
    jira: "Jira",
    teamcity: "TeamCity",
    telegram: "Telegram",
  };
  return labels[provider];
}

function linkTitle(link: ExternalLinkRead): string {
  return `${providerLabel(link.provider)} ${link.sync_state}`;
}

function syncStateClass(link: ExternalLinkRead): string {
  return `is-${link.sync_state}`;
}

function columnToneClass(index: number): string {
  return ["inbox", "active", "blocked", "done"][index % 4] ?? "active";
}

function statusToneClass(status: TaskStatus): string {
  return `is-${status.replaceAll("_", "-")}`;
}

function syncBadgeVariant(task: TaskRead): "brand" | "neutral" | "success" | "warning" | "danger" {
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

function taskAuraClass(task: TaskRead): string {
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

function isColumnDragTarget(column: KanbanColumnRead): boolean {
  return Boolean(state.draggedTaskId && state.draggedTaskId !== column.id);
}

function isColumnPulsing(column: KanbanColumnRead): boolean {
  return state.dropPulseColumnId === column.id;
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
              @submit.prevent="addTask"
            >
              <input
                v-model="state.newTaskTitle"
                class="task-mesh-input"
                type="text"
                name="title"
                placeholder="Capture new signal"
                autocomplete="off"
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
            @change="selectProject(($event.target as HTMLSelectElement).value)"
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
              @drop.prevent="dropOnColumn(column)"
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
                  @dragstart="startDrag(task.id)"
                  @dragend="endDrag"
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
