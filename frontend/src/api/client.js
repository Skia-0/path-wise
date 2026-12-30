const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;
const TOKEN_KEY = "pathwise_token";

export const SESSION_EXPIRED_EVENT = "pathwise:session-expired";
export const SERVER_WAKING_EVENT = "pathwise:server-waking";
export const SERVER_READY_EVENT = "pathwise:server-ready";

export class ApiError extends Error {
  constructor(message, status, detail) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

const SERVER_ERROR = "Something went wrong on our side. Please try again in a moment.";

function extractMessage(data, status) {
  // A 500 can carry technical details that mean nothing to a student.
  if (status === 500) return SERVER_ERROR;
  if (status === 429) {
    return "Too many attempts. Please wait a few minutes before trying again.";
  }
  const detail = data?.detail;
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => item?.msg?.replace(/^Value error, /, "")).filter(Boolean);
    if (messages.length > 0) {
      return messages.join("; ");
    }
  }
  return SERVER_ERROR;
}

let activeSlowRequests = 0;

export async function apiRequest(path, { method = "GET", body, auth = true } = {}) {
  if (!API_BASE_URL) {
    throw new ApiError(
      "VITE_API_BASE_URL is not set. Check frontend/.env.local and restart npm run dev.",
      0,
      null
    );
  }

  const headers = { Accept: "application/json" };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (auth) {
    const token = getToken();
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
  }

  let isSlow = false;

  const wakingTimer = setTimeout(() => {
    isSlow = true;
    activeSlowRequests++;
    window.dispatchEvent(new Event(SERVER_WAKING_EVENT));
  }, 2500);

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(
      "Can't reach Path-Wise. Check your internet connection and try again.",
      0,
      null
    );
  } finally {
    clearTimeout(wakingTimer);
    if (isSlow) {
      activeSlowRequests = Math.max(0, activeSlowRequests - 1);
      if (activeSlowRequests === 0) {
        window.dispatchEvent(new Event(SERVER_READY_EVENT));
      }
    }
  }

  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    if (response.status === 401 && auth) {
      clearToken();
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
    }
    throw new ApiError(extractMessage(data, response.status), response.status, data?.detail ?? null);
  }

  return data;
}

export const api = {
  get: (path, options) => apiRequest(path, { ...options, method: "GET" }),
  post: (path, body, options) => apiRequest(path, { ...options, method: "POST", body }),
};

export async function downloadFile(path, filename) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      headers: { Authorization: `Bearer ${getToken()}` },
    });
  } catch {
    throw new ApiError("Can't reach Path-Wise. Check your internet connection and try again.", 0, null);
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new ApiError(extractMessage(data, response.status), response.status, data?.detail ?? null);
  }
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
