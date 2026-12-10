import { afterEach, describe, expect, it, vi } from "vitest";
import { API_BASE, getAnalysis, getHealth, getTransfers } from "./api.js";

afterEach(() => vi.unstubAllGlobals());

describe("api.js", () => {
  it("sends a plain GET: only the URL and the abort signal, no headers or body", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: "ok" }) });
    vi.stubGlobal("fetch", fetchMock);
    const signal = new AbortController().signal;

    await getAnalysis("2026-11-30", signal);

    expect(fetchMock).toHaveBeenCalledWith(`${API_BASE}/api/analysis?date=2026-11-30`, { signal });
  });

  it("marks a network failure and keeps the 'Backend not reachable' message", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    const error = await getHealth().catch((e) => e);

    expect(error.message).toBe(`Backend not reachable at ${API_BASE}.`);
    expect(error.isNetworkError).toBe(true);
  });

  it("passes on the backend's error message for an HTTP error", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 400,
        json: async () => ({ detail: "date must be between 2026-06-01 and 2026-11-30" }),
      }),
    );

    const error = await getAnalysis("2026-12-01").catch((e) => e);

    expect(error.message).toBe("date must be between 2026-06-01 and 2026-11-30");
    expect(error.isNetworkError).toBeUndefined();
  });

  it("requests transfers with a plain GET for the date", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ suggestions: [] }) });
    vi.stubGlobal("fetch", fetchMock);
    const signal = new AbortController().signal;

    await getTransfers("2026-11-30", signal);

    expect(fetchMock).toHaveBeenCalledWith(`${API_BASE}/api/transfers?date=2026-11-30`, { signal });
  });
});
