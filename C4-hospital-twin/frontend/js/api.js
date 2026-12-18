/**
 * Thin wrapper around the REST API exposed by the FastAPI backend.
 * All functions return parsed JSON and throw on non-2xx responses.
 */
const API_BASE = ""; // same-origin: FastAPI serves this frontend too

async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`API ${path} failed: ${res.status} ${body}`);
  }
  return res.json();
}

const Api = {
  getLayout: () => apiFetch("/api/layout"),
  getState: () => apiFetch("/api/state"),
  getHistory: (deptId, hours = 24) => apiFetch(`/api/history/${deptId}?hours=${hours}`),
  control: (action, speedFactor) =>
    apiFetch("/api/control", {
      method: "POST",
      body: JSON.stringify({ action, speed_factor: speedFactor ?? null }),
    }),
  getForecast: (deptId, hours = 12) => apiFetch(`/api/ai/forecast/${deptId}?hours=${hours}`),
  getAnomalies: () => apiFetch("/api/ai/anomalies"),
  getRecommendations: () => apiFetch("/api/ai/recommendations"),
};

window.Api = Api;
