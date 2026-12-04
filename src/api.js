const API_ROOT = "/api";

async function request(path, options = {}) {
  const response = await fetch(`${API_ROOT}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.error || `API error: ${response.status}`);
  }
  return payload;
}

export const api = {
  health: () => request("/health"),
  config: () => request("/config"),
  zones: () => request("/zones"),
  grid: () => request("/grid"),
  summary: () => request("/summary"),

  // Update one zone, e.g. { id: "S01", x: 0, y: 0, z: 4 }.
  updateZone: (zone) => request("/zones", {
    method: "POST",
    body: JSON.stringify(zone),
  }),

  // Replace the entire configured zone array.
  replaceZones: (zones) => request("/zones", {
    method: "PUT",
    body: JSON.stringify({ zones }),
  }),
};
