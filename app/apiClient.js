export const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL || "").replace(/\/$/, "");

export function apiUrl(path) {
  return `${API_BASE}${path}`;
}

export function assetUrl(path) {
  if (!path) return "";
  if (/^(?:https?:|data:|blob:)/i.test(path)) return path;
  return `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;
}

export async function apiRequest(path, options = {}) {
  const response = await fetch(apiUrl(path), options);
  const contentType = response.headers.get("content-type") || "";
  const body = contentType.includes("application/json") ? await response.json() : await response.text();
  if (!response.ok) {
    const message = typeof body === "object" ? body.detail || body.error : body;
    const error = new Error(message || `Request failed with status ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return body;
}

export function adminHeaders(token, extra = {}) {
  return { ...extra, Authorization: `Bearer ${token}` };
}

export function getVisitorId() {
  if (typeof window === "undefined") return "server";
  const key = "portfolio_blog_visitor";
  let value = window.localStorage.getItem(key);
  if (!value) {
    value = typeof globalThis.crypto?.randomUUID === "function" ? globalThis.crypto.randomUUID() : `visitor-${Date.now()}`;
    window.localStorage.setItem(key, value);
  }
  return value;
}
