import { flushPromises, mount } from "@vue/test-utils";

import HomePage from "@/pages/home/ui/HomePage.vue";

describe("HomePage", () => {
  it("renders the task mesh workspace from project and board API data", async () => {
    mockTaskMeshResponses();

    const wrapper = mount(HomePage);

    await flushPromises();
    await flushPromises();

    expect(wrapper.text()).toContain("Runa Task Mesh");
    expect(wrapper.text()).toContain("Integration Control");
    expect(wrapper.text()).toContain("Trace failing TeamCity build");
    expect(wrapper.text()).toContain("Local source of truth");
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
            type: "local",
            sync_enabled: false,
            projects: [{ id: "project-1", group_id: "group-1", name: "Integration Control" }],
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
            tasks: [
              {
                id: "task-1",
                project_id: "project-1",
                title: "Trace failing TeamCity build",
                description: "",
                status: "todo",
                column_id: "column-1",
                created_at: "2026-04-27T10:00:00Z",
                updated_at: "2026-04-27T10:00:00Z",
                sync_policy: "manual",
                external_links: [],
              },
            ],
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
