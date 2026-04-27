<script setup lang="ts">
import UiBadge from "@ww/core/components/display/UiBadge.vue";
import UiCard from "@ww/core/components/display/UiCard.vue";
import { onMounted } from "vue";

import { useTaskBoard } from "@/features/task-board/model/useTaskBoard";
import { trackPageMountComplete } from "@/shared/observability";

const {
  state,
  selectedProject,
  initialize,
  selectProject,
  addTask,
  startDrag,
  dropOnColumn,
} = useTaskBoard();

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
</script>

<template>
  <section
    class="ui-dashboard-layout"
    data-ui-region="shell"
  >
    <aside
      class="ui-dashboard-layout__aside"
      data-ui-region="aside"
    >
      <div
        class="ui-dashboard-layout__aside-header"
        data-ui-slot="aside-header"
      >
        <div class="task-mesh-brand">
          <span class="task-mesh-brand__mark">R</span>
          <div>
            <p class="task-mesh-brand__name">
              Runa Task Mesh
            </p>
            <p class="task-mesh-brand__meta">
              Local control plane
            </p>
          </div>
        </div>
      </div>

      <div
        class="ui-dashboard-layout__aside-content"
        data-ui-region="aside-content"
        data-ui-scroll="true"
        data-ui-slot="aside-content"
        role="region"
        aria-label="Workspace navigation"
        tabindex="0"
      >
        <section class="task-mesh-side-section">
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
        </section>

        <section class="task-mesh-side-section">
          <div class="task-mesh-section-heading">
            <span>Activity</span>
            <UiBadge variant="neutral">
              {{ state.activity.length }}
            </UiBadge>
          </div>
          <ol class="task-mesh-activity">
            <li
              v-for="item in state.activity"
              :key="item.id"
              class="task-mesh-activity__item"
            >
              <span class="task-mesh-activity__time">{{ formatTime(item.occurredAt) }}</span>
              <span class="task-mesh-activity__label">{{ item.label }}</span>
              <span class="task-mesh-activity__detail">{{ item.detail }}</span>
            </li>
            <li
              v-if="state.activity.length === 0"
              class="task-mesh-activity__empty"
            >
              No local events yet.
            </li>
          </ol>
        </section>
      </div>

      <div
        class="ui-dashboard-layout__aside-actions"
        data-ui-slot="aside-actions"
      >
        <UiBadge variant="success">
          Local source of truth
        </UiBadge>
      </div>
    </aside>

    <section
      class="ui-dashboard-layout__main"
      data-ui-region="main"
    >
      <header
        class="ui-dashboard-layout__header"
        data-ui-region="header"
      >
        <div
          class="ui-dashboard-layout__header-content"
          data-ui-slot="header"
        >
          <div class="task-mesh-header">
            <div>
              <p class="task-mesh-kicker">
                Task orchestration mesh
              </p>
              <h1>{{ selectedProject?.name ?? "Workspace" }}</h1>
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
                placeholder="Capture task"
                autocomplete="off"
              >
              <button
                class="ui-button ui-button--tone-brand ui-button--appearance-solid ui-button--sm"
                type="submit"
                :disabled="state.saving"
              >
                Create
              </button>
            </form>
          </div>
        </div>

        <div
          class="ui-dashboard-layout__header-actions task-mesh-header-actions"
          data-ui-slot="header-actions"
        >
          <UiBadge
            v-if="state.board"
            variant="brand"
          >
            {{ state.board.columns.reduce((count, column) => count + column.tasks.length, 0) }} tasks
          </UiBadge>
        </div>
      </header>

      <section
        class="ui-dashboard-layout__content"
        data-ui-region="content"
        data-ui-scroll="true"
        role="region"
        aria-label="Task board"
        tabindex="0"
      >
        <section
          v-if="state.error"
          class="task-mesh-alert"
        >
          {{ state.error }}
        </section>

        <section
          v-if="state.loading"
          class="task-mesh-loading"
        >
          Loading workspace...
        </section>

        <section
          v-else-if="state.board"
          class="task-mesh-board"
        >
          <section
            v-for="column in state.board.columns"
            :key="column.id"
            class="task-mesh-column"
            @dragover.prevent
            @drop.prevent="dropOnColumn(column)"
          >
            <header class="task-mesh-column__header">
              <span>{{ column.name }}</span>
              <UiBadge variant="neutral">
                {{ column.tasks.length }}
              </UiBadge>
            </header>

            <div class="task-mesh-column__tasks">
              <UiCard
                v-for="task in column.tasks"
                :key="task.id"
                class="task-mesh-card"
                draggable="true"
                @dragstart="startDrag(task.id)"
              >
                <template #header>
                  <div class="task-mesh-card__header">
                    <span class="task-mesh-card__title">{{ task.title }}</span>
                    <UiBadge :variant="task.sync_policy === 'bidirectional' ? 'brand' : 'neutral'">
                      {{ task.sync_policy }}
                    </UiBadge>
                  </div>
                </template>

                <p
                  v-if="task.description"
                  class="task-mesh-card__description"
                >
                  {{ task.description }}
                </p>
                <div class="task-mesh-card__meta">
                  <span>{{ task.status.replace("_", " ") }}</span>
                  <span>{{ task.external_links.length }} links</span>
                </div>
              </UiCard>
            </div>
          </section>
        </section>
      </section>
    </section>
  </section>
</template>
