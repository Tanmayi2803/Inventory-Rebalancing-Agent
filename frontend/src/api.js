// The only place that talks to the backend. Plain GET requests:
// no request body, no Content-Type and no custom headers.
// The frontend never calls Gemini and never holds an API key.

export const API_BASE = "http://127.0.0.1:8000";

async function get(path, signal) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, { signal });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    const networkError = new Error(`Backend not reachable at ${API_BASE}.`);
    networkError.isNetworkError = true; // no HTTP response at all
    throw networkError;
  }
  if (!response.ok) {
    let detail = null;
    try {
      detail = (await response.json()).detail;
    } catch {
      // the body was not JSON; fall back to the status code below
    }
    throw new Error(detail ?? `Request failed with HTTP ${response.status}.`);
  }
  return response.json();
}

export const getHealth = (signal) => get("/api/health", signal);
export const getMetadata = (signal) => get("/api/metadata", signal);
export const getAnalysis = (date, signal) =>
  get(`/api/analysis?date=${encodeURIComponent(date)}`, signal);
export const getSummary = (date, signal) =>
  get(`/api/summary?date=${encodeURIComponent(date)}`, signal);
export const getTransfers = (date, signal) =>
  get(`/api/transfers?date=${encodeURIComponent(date)}`, signal);
