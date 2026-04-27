import { afterEach, vi } from "vitest";

vi.stubGlobal("scrollTo", vi.fn());
vi.stubGlobal("EventSource", class MockEventSource {
  close = vi.fn();
  addEventListener = vi.fn();
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.stubGlobal("scrollTo", vi.fn());
  vi.stubGlobal("EventSource", class MockEventSource {
    close = vi.fn();
    addEventListener = vi.fn();
  });
});
