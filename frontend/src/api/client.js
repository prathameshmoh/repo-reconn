const API_BASE = import.meta.env.VITE_API_BASE || "/api";

async function handleResponse(res) {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || JSON.stringify(body);
    } catch {
      // ignore parse errors, use statusText
    }
    throw new Error(`API error (${res.status}): ${detail}`);
  }
  return res.json();
}

export async function fetchDomains() {
  const res = await fetch(`${API_BASE}/domains`);
  return handleResponse(res);
}

export async function searchRepositories({ domain, description, filters }) {
  const res = await fetch(`${API_BASE}/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ domain, description, filters }),
  });
  return handleResponse(res);
}

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/meta/health`);
  return handleResponse(res);
}
