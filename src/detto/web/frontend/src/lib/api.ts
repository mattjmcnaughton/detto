const API_BASE = import.meta.env.VITE_API_URL ?? "";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

// Writes carry the session's CSRF token, read from /api/auth/session at start.
let csrfToken = "";
export function setCsrfToken(token: string) {
  csrfToken = token;
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const method = init?.method ?? "GET";
  const headers = new Headers(init?.headers);
  if (method !== "GET") {
    headers.set("content-type", "application/json");
    headers.set("x-csrf-token", csrfToken);
  }
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers, credentials: "same-origin" });
  if (!res.ok) {
    let message = res.statusText;
    try {
      message = (await res.json()).detail ?? message;
    } catch {
      // Not JSON; keep the status text.
    }
    throw new ApiError(res.status, typeof message === "string" ? message : "Request failed");
  }
  return res.json() as Promise<T>;
}

export type Capture = { id: string; body_md: string; idea_id: string | null; created_at: string };
export type IdeaSummary = {
  id: string;
  title: string;
  summary_md: string;
  capture_count: number;
  last_capture_at: string | null;
  updated_at: string;
};
export type IdeaDetail = IdeaSummary & { captures: Capture[] };
export type IdeaList = { ideas: IdeaSummary[]; unfiled_count: number };
export type Session = { email: string; csrf_token: string };

/** Where a note goes: an existing idea, a new one, or nowhere yet. */
export type Filing = { idea_id?: string; new_idea_title?: string };

export const api = {
  session: () => apiFetch<Session>("/api/auth/session"),
  logout: () => apiFetch<{ signed_out: boolean }>("/api/auth/logout", { method: "POST" }),
  ideas: () => apiFetch<IdeaList>("/api/ideas"),
  idea: (id: string) => apiFetch<IdeaDetail>(`/api/ideas/${id}`),
  unfiled: () => apiFetch<{ captures: Capture[] }>("/api/captures/unfiled"),
  capture: (body_md: string, filing: Filing) =>
    apiFetch<Capture>("/api/captures", {
      method: "POST",
      body: JSON.stringify({ body_md, ...filing }),
    }),
  file: (captureId: string, filing: Filing) =>
    apiFetch<Capture>(`/api/captures/${captureId}`, {
      method: "PATCH",
      body: JSON.stringify(filing),
    }),
};

export function sessionsLabel(idea: IdeaSummary): string {
  const n = idea.capture_count;
  if (n === 0) return "No notes yet";
  const when = idea.last_capture_at ? `, last ${shortDate(idea.last_capture_at)}` : "";
  return `${n} ${n === 1 ? "note" : "notes"}${when}`;
}

export function shortDate(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function dateTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}
