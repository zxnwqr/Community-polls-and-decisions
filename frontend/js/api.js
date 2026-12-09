// Single fetch wrapper used by every page.
// - adds the Bearer token
// - checks response.ok and turns the backend {"detail": "..."} into an Error
// - on 401 for an authenticated request: logs out and redirects to the login page

export const API_BASE_URL = "http://localhost:8000/api";

const TOKEN_KEY = "polls_token"; // localStorage holds ONLY the JWT, never app data

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function logout() {
  localStorage.removeItem(TOKEN_KEY);
}

export function isLoggedIn() {
  return Boolean(getToken());
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export function redirectToLogin() {
  const next = window.location.pathname.split("/").pop() + window.location.search;
  window.location.href = `login.html?next=${encodeURIComponent(next)}`;
}

export async function apiRequest(path, { method = "GET", body } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError("Cannot reach the server. Is the backend running?", 0);
  }

  if (response.status === 401 && token) {
    // Token expired or invalid: end the session
    logout();
    redirectToLogin();
    throw new ApiError("Your session has expired. Please log in again.", 401);
  }

  if (response.status === 204) return null;

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const message = data && typeof data.detail === "string" ? data.detail : `Request failed (${response.status})`;
    throw new ApiError(message, response.status);
  }
  return data;
}
