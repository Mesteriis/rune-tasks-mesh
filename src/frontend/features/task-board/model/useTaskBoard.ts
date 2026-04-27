import {
  computed,
  onBeforeUnmount,
  reactive,
  ref,
} from "vue";

import {
  type BackupStatusRead,
  readBackupStatus,
  readSyncStatus,
  readSystemHealth,
  readSystemMetrics,
  readSystemStatus,
  type SyncStatusRead,
  type SystemHealthRead,
  type SystemMetricsRead,
  type SystemStatusRead,
} from "@/entities/operations";
import {
  createProject,
  createProjectGroup,
  listProjectGroups,
  type ProjectGroupRead,
  type ProjectRead,
} from "@/entities/project";
import {
  createTask,
  createTaskColumn,
  type KanbanBoardRead,
  type KanbanColumnRead,
  moveTask as moveTaskRequest,
  readKanbanBoard,
  type TaskRead,
  type TaskStatus,
} from "@/entities/task";

interface ActivityItem {
  id: string;
  label: string;
  detail: string;
  occurredAt: string;
}

interface TaskBoardState {
  groups: ProjectGroupRead[];
  projects: ProjectRead[];
  selectedProjectId: string;
  board: KanbanBoardRead | null;
  loading: boolean;
  saving: boolean;
  error: string;
  newTaskTitle: string;
  draggedTaskId: string;
  dropPulseColumnId: string;
  recentTaskIds: string[];
  backupStatus: BackupStatusRead | null;
  syncStatus: SyncStatusRead | null;
  systemStatus: SystemStatusRead | null;
  systemHealth: SystemHealthRead | null;
  systemMetrics: SystemMetricsRead | null;
  activity: ActivityItem[];
}

const DEFAULT_COLUMNS = [
  { name: "Inbox" },
  { name: "Active" },
  { name: "Blocked" },
  { name: "Done" },
] as const;

export function useTaskBoard() {
  const state = reactive<TaskBoardState>({
    groups: [],
    projects: [],
    selectedProjectId: "",
    board: null,
    loading: false,
    saving: false,
    error: "",
    newTaskTitle: "",
    draggedTaskId: "",
    dropPulseColumnId: "",
    recentTaskIds: [],
    backupStatus: null,
    syncStatus: null,
    systemStatus: null,
    systemHealth: null,
    systemMetrics: null,
    activity: [],
  });
  const eventSource = ref<EventSource | null>(null);
  const pulseTimers: ReturnType<typeof globalThis.setTimeout>[] = [];

  const selectedProject = computed(() => (
    state.projects.find((project) => project.id === state.selectedProjectId) ?? null
  ));

  function pushActivity(label: string, detail: string): void {
    state.activity = [
      {
        id: randomId(),
        label,
        detail,
        occurredAt: new Date().toISOString(),
      },
      ...state.activity,
    ].slice(0, 30);
  }

  function findTask(taskId: string): TaskRead | null {
    return findTaskInBoard(state.board, taskId);
  }

  function markTaskPulse(taskId: string | undefined | null): void {
    if (!taskId) {
      return;
    }

    state.recentTaskIds = [taskId, ...state.recentTaskIds.filter((id) => id !== taskId)].slice(0, 12);
    pulseTimers.push(globalThis.setTimeout(() => {
      state.recentTaskIds = state.recentTaskIds.filter((id) => id !== taskId);
    }, 1800));
  }

  function markColumnPulse(columnId: string): void {
    state.dropPulseColumnId = columnId;
    pulseTimers.push(globalThis.setTimeout(() => {
      if (state.dropPulseColumnId === columnId) {
        state.dropPulseColumnId = "";
      }
    }, 900));
  }

  async function initialize(): Promise<void> {
    state.loading = true;
    state.error = "";
    try {
      await loadProjects();
      await ensureWorkspace();
      await Promise.all([loadBoard(), loadOperationsStatus()]);
      connectEventStream();
    } catch (error: unknown) {
      state.error = normalizeError(error);
    } finally {
      state.loading = false;
    }
  }

  async function loadProjects(): Promise<void> {
    const response = await listProjectGroups();
    state.groups = [...response.groups];
    state.projects = response.groups.flatMap((group) => [...group.projects]);
    state.selectedProjectId = state.selectedProjectId || state.projects[0]?.id || "";
  }

  async function ensureWorkspace(): Promise<void> {
    if (state.projects.length > 0) {
      return;
    }

    const group = await createProjectGroup({ name: "Runa Mesh" });
    const project = await createProject({ group_id: group.id, name: "Integration Control" });
    state.groups = [{ ...group, projects: [project] }];
    state.projects = [project];
    state.selectedProjectId = project.id;

    await Promise.all(
      DEFAULT_COLUMNS.map((column, index) => createTaskColumn({
        project_id: project.id,
        name: column.name,
        order: index,
      })),
    );
  }

  async function loadBoard(): Promise<void> {
    if (!state.selectedProjectId) {
      state.board = null;
      return;
    }

    let board = await readKanbanBoard(state.selectedProjectId);
    if (board.columns.length === 0) {
      await Promise.all(
        DEFAULT_COLUMNS.map((column, index) => createTaskColumn({
          project_id: state.selectedProjectId,
          name: column.name,
          order: index,
        })),
      );
      board = await readKanbanBoard(state.selectedProjectId);
    }
    state.board = board;
  }

  async function loadOperationsStatus(): Promise<void> {
    try {
      const [backupStatus, syncStatus, systemStatus, systemHealth, systemMetrics] = await Promise.all([
        readBackupStatus(),
        readSyncStatus(),
        readSystemStatus(),
        readSystemHealth(),
        readSystemMetrics(),
      ]);
      state.backupStatus = backupStatus;
      state.syncStatus = syncStatus;
      state.systemStatus = systemStatus;
      state.systemHealth = systemHealth;
      state.systemMetrics = systemMetrics;
    } catch {
      state.backupStatus = null;
      state.syncStatus = null;
      state.systemStatus = null;
      state.systemHealth = null;
      state.systemMetrics = null;
    }
  }

  async function selectProject(projectId: string): Promise<void> {
    state.selectedProjectId = projectId;
    state.error = "";
    await loadBoard();
  }

  async function addTask(): Promise<void> {
    const title = state.newTaskTitle.trim();
    const targetColumn = state.board?.columns[0];
    if (!state.board || !targetColumn || !title) {
      return;
    }

    const optimisticTask = buildOptimisticTask(
      state.board.project_id,
      targetColumn.id,
      title,
      statusForColumn(targetColumn),
    );
    state.newTaskTitle = "";
    state.board = addTaskToBoard(state.board, optimisticTask, targetColumn.id);
    markTaskPulse(optimisticTask.id);
    state.saving = true;

    try {
      const created = await createTask({
        project_id: state.board.project_id,
        title,
        description: "",
        status: statusForColumn(targetColumn),
        column_id: targetColumn.id,
        sync_policy: "manual",
      });
      state.board = replaceTask(state.board, optimisticTask.id, created);
      markTaskPulse(created.id);
      pushActivity("Task created", created.title);
    } catch (error: unknown) {
      state.error = normalizeError(error);
      await loadBoard();
    } finally {
      state.saving = false;
    }
  }

  async function moveTask(task: TaskRead, targetColumn: KanbanColumnRead): Promise<void> {
    if (!state.board || task.column_id === targetColumn.id) {
      return;
    }

    const previousBoard = structuredClone(state.board) as KanbanBoardRead;
    state.board = moveTaskInBoard(state.board, task.id, targetColumn.id, statusForColumn(targetColumn));

    try {
      const moved = await moveTaskRequest(task.id, {
        column_id: targetColumn.id,
        status: statusForColumn(targetColumn),
      });
      state.board = replaceTask(state.board, task.id, moved);
      markTaskPulse(moved.id);
      markColumnPulse(targetColumn.id);
      pushActivity("Task moved", `${moved.title} -> ${targetColumn.name}`);
    } catch (error: unknown) {
      state.error = normalizeError(error);
      state.board = previousBoard;
    }
  }

  function startDrag(taskId: string): void {
    state.draggedTaskId = taskId;
  }

  function endDrag(): void {
    state.draggedTaskId = "";
  }

  async function dropOnColumn(column: KanbanColumnRead): Promise<void> {
    const task = findTask(state.draggedTaskId);
    state.draggedTaskId = "";
    if (task) {
      await moveTask(task, column);
    }
  }

  function connectEventStream(): void {
    eventSource.value?.close();
    const source = new EventSource("/api/v1/events/stream");
    eventSource.value = source;

    for (const eventName of [
      "task_created",
      "task_updated",
      "task_moved",
      "external_update_received",
      "sync_update_applied",
      "sync_conflict",
    ]) {
      source.addEventListener(eventName, (event) => {
        const payload = parseSsePayload(event);
        const taskId = payload.payload?.task_id;
        pushActivity(eventName.replaceAll("_", " "), taskId ?? payload.payload?.external_id ?? "mesh event");
        void loadBoard().then(() => {
          void loadOperationsStatus();
          markTaskPulse(taskId);
        });
      });
    }
    for (const eventName of ["backup_completed", "backup_failed", "restore_completed", "restore_failed"]) {
      source.addEventListener(eventName, (event) => {
        const payload = parseSsePayload(event);
        pushActivity(eventName.replaceAll("_", " "), payload.payload?.status ?? "backup event");
        void loadOperationsStatus();
      });
    }
  }

  onBeforeUnmount(() => {
    eventSource.value?.close();
    pulseTimers.forEach((timerId) => {
      globalThis.clearTimeout(timerId);
    });
  });

  return {
    state,
    selectedProject,
    initialize,
    selectProject,
    addTask,
    startDrag,
    endDrag,
    dropOnColumn,
  };
}

function buildOptimisticTask(projectId: string, columnId: string, title: string, status: TaskStatus): TaskRead {
  const now = new Date().toISOString();
  return {
    id: `optimistic-${randomId()}`,
    project_id: projectId,
    title,
    description: "",
    status,
    column_id: columnId,
    created_at: now,
    updated_at: now,
    sync_policy: "manual",
    entity_version: 0,
    external_links: [],
  };
}

function addTaskToBoard(board: KanbanBoardRead, task: TaskRead, columnId: string): KanbanBoardRead {
  return {
    ...board,
    columns: board.columns.map((column) => (
      column.id === columnId ? { ...column, tasks: [task, ...column.tasks] } : column
    )),
  };
}

function moveTaskInBoard(
  board: KanbanBoardRead,
  taskId: string,
  columnId: string,
  status: TaskStatus,
): KanbanBoardRead {
  let movedTask: TaskRead | null = null;
  const columnsWithoutTask = board.columns.map((column) => {
    const remainingTasks = column.tasks.filter((task) => {
      if (task.id === taskId) {
        movedTask = { ...task, column_id: columnId, status };
        return false;
      }
      return true;
    });
    return { ...column, tasks: remainingTasks };
  });

  if (!movedTask) {
    return board;
  }

  return {
    ...board,
    columns: columnsWithoutTask.map((column) => (
      column.id === columnId ? { ...column, tasks: [movedTask as TaskRead, ...column.tasks] } : column
    )),
  };
}

function replaceTask(board: KanbanBoardRead | null, taskId: string, replacement: TaskRead): KanbanBoardRead | null {
  if (!board) {
    return null;
  }
  return {
    ...board,
    columns: board.columns.map((column) => ({
      ...column,
      tasks: column.tasks.map((task) => (task.id === taskId ? replacement : task)),
    })),
  };
}

function findTaskInBoard(board: KanbanBoardRead | null, taskId: string): TaskRead | null {
  return board?.columns.flatMap((column) => [...column.tasks]).find((task) => task.id === taskId) ?? null;
}

function statusForColumn(column: KanbanColumnRead): TaskStatus {
  const normalizedName = column.name.toLowerCase();
  if (normalizedName.includes("active")) {
    return "in_progress";
  }
  if (normalizedName.includes("blocked")) {
    return "blocked";
  }
  if (normalizedName.includes("done")) {
    return "done";
  }
  return "todo";
}

function normalizeError(error: unknown): string {
  return error instanceof Error ? error.message : "Task mesh request failed.";
}

function randomId(): string {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function parseSsePayload(event: Event): { payload?: { external_id?: string; status?: string; task_id?: string } } {
  if (!(event instanceof MessageEvent) || typeof event.data !== "string") {
    return {};
  }
  try {
    return JSON.parse(event.data) as { payload?: { task_id?: string } };
  } catch {
    return {};
  }
}
