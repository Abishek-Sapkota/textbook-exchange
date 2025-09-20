export class ApiError extends Error {
  readonly status: number;
  readonly fields: Record<string, string>;

  constructor(status: number, message: string, fields: Record<string, string> = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fields = fields;
  }
}

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

// Read on every request: Django rotates the token at login.
function csrfToken(): string | null {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]*)/);
  return match?.[1] ? decodeURIComponent(match[1]) : null;
}

function text(value: unknown): string {
  if (Array.isArray(value)) return value.map(text).join(" ");
  if (value && typeof value === "object") return Object.values(value).map(text).join(" ");
  return String(value);
}

export function parseError(status: number, data: unknown): ApiError {
  const fields: Record<string, string> = {};
  let message = "";

  if (Array.isArray(data)) {
    message = text(data);
  } else if (data && typeof data === "object") {
    for (const [name, value] of Object.entries(data)) {
      if (name === "detail" || name === "non_field_errors") message = text(value);
      else fields[name] = text(value);
    }
  }

  if (!message && Object.keys(fields).length === 0) {
    message =
      status >= 500
        ? "Something broke on our side. Try again in a minute."
        : status === 404
          ? "We can't find that. It may have been removed."
          : "That didn't work. Reload the page and try again.";
  }
  return new ApiError(status, message, fields);
}

async function send(url: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(url, { ...init, credentials: "same-origin" });
  } catch {
    throw new ApiError(0, "Could not reach the server. Check your connection and try again.");
  }
}

/** JSON, unless there is a file to send. */
function encode(body: unknown): string | FormData {
  const entries = Object.entries(body ?? {});
  if (!entries.some(([, value]) => value instanceof File)) return JSON.stringify(body);
  const form = new FormData();
  for (const [name, value] of entries) form.set(name, value instanceof File ? value : String(value));
  return form;
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  const encoded = body === undefined ? undefined : encode(body);
  // The browser sets the type for a form, because it has to add the boundary.
  if (typeof encoded === "string") headers["Content-Type"] = "application/json";

  if (!SAFE_METHODS.has(method)) {
    if (!csrfToken()) await send("/api/auth/csrf/", { method: "GET" });
    const token = csrfToken();
    if (token) headers["X-CSRFToken"] = token;
  }

  const response = await send(`/api${path}`, {
    method,
    headers,
    body: encoded,
  });
  const data: unknown = response.status === 204 ? undefined : await response.json().catch(() => null);
  if (!response.ok) throw parseError(response.status, data);
  if (data === null) throw new ApiError(response.status, "The server sent an unreadable reply.");
  return data as T;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T = void>(path: string, body?: unknown) => request<T>("POST", path, body),
  patch: <T>(path: string, body: unknown) => request<T>("PATCH", path, body),
  delete: (path: string) => request<void>("DELETE", path),
};

export function query(params: Record<string, string | number | boolean | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [name, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(name, String(value));
  }
  const result = search.toString();
  return result ? `?${result}` : "";
}
