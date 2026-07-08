// All requests go through the FastAPI backend. The base URL is
// environment-driven - never hardcode a deployed backend URL here.
// Configure via VITE_API_BASE_URL (see .env.example); falls back to the
// local FastAPI dev server.
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

async function getJson(path) {
  const res = await fetch(`${API_BASE_URL}${path}`);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const error = new Error(body.detail || `Request failed: ${res.status}`);
    error.status = res.status;
    throw error;
  }
  return res.json();
}

export function fetchMsmeList() {
  return getJson("/msmes");
}

export function fetchMsmeDetail(msmeId) {
  return getJson(`/msmes/${msmeId}`);
}

export function fetchExplanation(msmeId) {
  return getJson(`/msmes/${msmeId}/explanation`);
}
