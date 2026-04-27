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
            tasks: [],
          },
        ],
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
