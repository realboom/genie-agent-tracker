export class ApiError extends Error {
  status: number;
  errors: Record<string, string>;
  stale: boolean;
  constructor(status: number, message: string, errors: Record<string, string> = {}, stale = false) {
    super(message);
    this.status = status;
    this.errors = errors;
    this.stale = stale;
  }
}

const VIEW_AS_KEY = "genie-tracker-view-as";

export const getViewAs = () => localStorage.getItem(VIEW_AS_KEY) || "";
export const setViewAs = (id: string) => {
  if (id) localStorage.setItem(VIEW_AS_KEY, id);
  else localStorage.removeItem(VIEW_AS_KEY);
};

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const viewAs = getViewAs();
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(viewAs ? { "X-View-As": viewAs } : {}), ...(init.headers || {}) },
  });
  const isJson = (res.headers.get("content-type") || "").includes("application/json");
  const body = isJson ? await res.json() : await res.text();
  if (!res.ok) {
    const b = (isJson ? body : {}) as { error?: string; errors?: Record<string, string>; stale?: boolean };
    throw new ApiError(res.status, b.error || `Request failed (${res.status})`, b.errors || {}, !!b.stale);
  }
  return body as T;
}

export const send = (method: string, body: unknown, headers: Record<string, string> = {}): RequestInit => ({
  method,
  body: JSON.stringify(body),
  headers,
});
