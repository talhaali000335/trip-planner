const API = import.meta.env.VITE_API_URL || "http://localhost:8000/api";

// Tokens live in sessionStorage (cleared when the tab closes). Short-lived access
// token + rotating refresh token limit the damage if one leaks.
let access = sessionStorage.getItem("access");
let refresh = sessionStorage.getItem("refresh");

export const isLoggedIn = () => Boolean(access || refresh);

function setTokens(a, r) {
  access = a;
  if (r) refresh = r;
  a ? sessionStorage.setItem("access", a) : sessionStorage.removeItem("access");
  r ? sessionStorage.setItem("refresh", r) : !a && sessionStorage.removeItem("refresh");
}

export function logout() {
  access = refresh = null;
  sessionStorage.clear();
}

async function raw(path, { method = "GET", body, auth = true } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (auth && access) headers.Authorization = `Bearer ${access}`;
  const res = await fetch(`${API}${path}`, { method, headers, body: body ? JSON.stringify(body) : undefined });
  return res;
}

async function request(path, opts = {}) {
  let res = await raw(path, opts);
  if (res.status === 401 && opts.auth !== false && refresh) {
    const r = await raw("/auth/refresh/", { method: "POST", body: { refresh }, auth: false });
    if (r.ok) {
      const d = await r.json();
      setTokens(d.access, d.refresh);
      res = await raw(path, opts);
    } else {
      logout();
      window.location.reload();
    }
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || data.detail || `Request failed (${res.status})`);
  return data;
}

export async function login(username, password) {
  const d = await request("/auth/login/", { method: "POST", body: { username, password }, auth: false });
  setTokens(d.access, d.refresh);
}
export async function register(username, password) {
  await request("/auth/register/", { method: "POST", body: { username, password }, auth: false });
  await login(username, password);
}
export const createTrip = (body) => request("/trips/", { method: "POST", body });
export const getTrip = (id) => request(`/trips/${id}/`);
export const listTrips = () => request("/trips/");
export const deleteTrip = (id) => request(`/trips/${id}/`, { method: "DELETE" });
export const decide = (id, action, feedback = "") =>
  request(`/trips/${id}/decision/`, { method: "POST", body: { action, feedback } });
