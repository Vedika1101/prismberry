const TOKEN_KEY = "prismberry_token";
const USER_KEY = "prismberry_user";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function getUser() {
  const raw = localStorage.getItem(USER_KEY);
  return raw ? JSON.parse(raw) : null;
}

export function setSession(token, user) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (!(options.body instanceof FormData) && options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(path, { ...options, headers });
  if (res.status === 401) {
    clearSession();
    if (!path.includes("/auth/login")) window.location.href = "/login";
  }
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) {
    const detail = data?.detail;
    const message = typeof detail === "string" ? detail : Array.isArray(detail) ? detail[0]?.msg : "Request failed";
    throw new Error(message);
  }
  return data;
}

export const api = {
  register: (body) => request("/api/auth/register", { method: "POST", body: JSON.stringify(body) }),
  login: (body) => request("/api/auth/login", { method: "POST", body: JSON.stringify(body) }),
  me: () => request("/api/auth/me"),
  claims: () => request("/api/claims"),
  claim: (id) => request(`/api/claims/${id}`),
  createClaim: () => request("/api/claims", { method: "POST" }),
  sendMessage: (id, content) =>
    request(`/api/claims/${id}/messages`, { method: "POST", body: JSON.stringify({ content }) }),
  uploadImage: (id, file) => {
    const form = new FormData();
    form.append("file", file);
    return request(`/api/claims/${id}/images`, { method: "POST", body: form });
  },
  imageUrl: (claimId, imageId) => `/api/claims/${claimId}/images/${imageId}?token=${getToken()}`,
  agentClaims: () => request("/api/agent/claims"),
  agentClaim: (id) => request(`/api/agent/claims/${id}`),
  resolve: (id, body) => request(`/api/agent/claims/${id}/resolve`, { method: "POST", body: JSON.stringify(body) }),
};

export function wsUrl(claimId) {
  const proto = window.location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${window.location.host}/ws/claims/${claimId}?token=${getToken()}`;
}
