<script setup lang="ts">
import { computed, onMounted } from "vue";

import type { KanbanColumnRead } from "@/entities/task";
import { useTaskBoard } from "@/features/task-board/model/useTaskBoard";
import { trackPageMountComplete } from "@/shared/observability";
import {
  type TaskMeshColumnView,
  type TaskMeshProjectView,
  type TaskMeshStateView,
  TaskMeshSurface,
} from "@/shared/ui";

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

const viewState = computed<TaskMeshStateView>(() => state);
const viewSelectedProject = computed<TaskMeshProjectView | null>(() => selectedProject.value);

onMounted(() => {
  void initialize().then(() => {
    trackPageMountComplete("task-mesh", {
      route: "home",
    });
  });
});

function updateNewTaskTitle(title: string): void {
  state.newTaskTitle = title;
}

async function handleDropOnColumn(column: TaskMeshColumnView): Promise<void> {
  await dropOnColumn(column as KanbanColumnRead);
}
</script>

<template>
  <TaskMeshSurface
    :state="viewState"
    :selected-project="viewSelectedProject"
    @add-task="addTask"
    @drop-on-column="handleDropOnColumn"
    @end-drag="endDrag"
    @select-project="selectProject"
    @start-drag="startDrag"
    @update-new-task-title="updateNewTaskTitle"
  />
</template>
