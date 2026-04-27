import { flushPromises, mount } from "@vue/test-utils";
import { createMemoryHistory } from "vue-router";

import App from "@/app/App.vue";
import { createAppRouter } from "@/app/router";

describe("App shell", () => {
  it("mounts the app and renders the task mesh route", async () => {
    mockTaskMeshResponses();

    const router = createAppRouter(createMemoryHistory());

    await router.push("/");
    await router.isReady();

    const wrapper = mount(App, {
      global: {
        plugins: [router],
      },
    });

    await flushPromises();

    expect(wrapper.text()).toContain("Runa Task Mesh");
    expect(wrapper.text()).toContain("Task orchestration mesh");
    expect(wrapper.text()).toContain("Integration Control");
  });
});

function mockTaskMeshResponses() {
  vi.stubGlobal(
    "fetch",
    vi.fn()
      .mockResolvedValueOnce(jsonResponse({
        groups: [
          {
            id: "group-1",
            name: "Runa Mesh",
            provider: null,
            type: "local",
            sync_enabled: false,
            config: {},
            projects: [
              {
                id: "project-1",
                group_id: "group-1",
                name: "Integration Control",
                external_id: null,
                sync_enabled: false,
              },
            ],
          },
        ],
      }))
      .mockResolvedValueOnce(jsonResponse({
        project_id: "project-1",
        project_name: "Integration Control",
        columns: [
          {
            id: "column-1",
            project_id: "project-1",
            name: "Inbox",
            order: 0,
            tasks: [],
          },
        ],
      }))
      .mockResolvedValueOnce(jsonResponse({
        status: "completed",
        last_backup_at: "2026-04-27T10:00:00Z",
        last_success_at: "2026-04-27T10:00:00Z",
        last_error: null,
      }))
      .mockResolvedValueOnce(jsonResponse({
        local_groups: 1,
        external_groups: 0,
        sync_enabled_groups: 0,
        external_links: 0,
        conflicted_links: 0,
      }))
      .mockResolvedValueOnce(jsonResponse({
        last_backup_at: "2026-04-27T10:00:00Z",
        last_sync_at: null,
        last_successful_backup_at: "2026-04-27T10:00:00Z",
        last_failed_backup_at: null,
        failed_jobs_count: 0,
        queue_depth_sync: 0,
        queue_depth_backup: 0,
        state_hash: "abcdef123456",
        last_invariant_check_at: "2026-04-27T10:00:00Z",
        drift_status: "ok",
        queue_health: "ok",
        system_mode: "normal",
      }))
      .mockResolvedValueOnce(jsonResponse({
        status: "ok",
        service: "Runa Task Mesh",
        checks: [],
        backup: "ok",
        sync: "ok",
        adapters: {},
      }))
      .mockResolvedValueOnce(jsonResponse({
        sync_duration: null,
        backup_duration: 25,
        tasks_count: 0,
        events_count: 0,
      })),
  );
}

function jsonResponse(payload: unknown): Partial<Response> {
  return {
    ok: true,
    status: 200,
    json: async () => payload,
  };
}
