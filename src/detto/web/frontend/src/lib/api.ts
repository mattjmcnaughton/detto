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

// Drafts and the editor --------------------------------------------------------

export type Source = "typed" | "said" | "ai";
export type Span = { start: number; end: number; source: Source };
export type NoteKind = "flag" | "question" | "keep" | "your_words";
export type EditorNote = {
  id: string;
  number: number;
  kind: NoteKind;
  text: string;
  quote: string;
  your_line: string | null;
  suggestion: string | null;
  /** Where the quote is in the current text; null once the author rewrote it. */
  start: number | null;
  end: number | null;
};
export type DraftSummary = {
  id: string;
  title: string;
  idea_id: string | null;
  words: number;
  ai_chars: number;
  reviewed: boolean;
  updated_at: string;
};
export type Draft = DraftSummary & {
  body_md: string;
  spans: Span[];
  revision: number;
  notes: EditorNote[];
};
export type Rule = { id: string | null; text: string; enabled: boolean; locked: boolean };
export type Sample = { id: string; title: string; body: string; why: string };
export type Skill = { id: string; name: string; description: string; instructions: string };
export type EditorSettings = {
  available: boolean;
  model: string;
  instructions_md: string;
  rules: Rule[];
  samples: Sample[];
  skills: Skill[];
};

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  body: body === undefined ? undefined : JSON.stringify(body),
});

async function noContent(path: string, init: RequestInit): Promise<void> {
  const headers = new Headers({ "x-csrf-token": csrfToken, "content-type": "application/json" });
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers, credentials: "same-origin" });
  if (!res.ok) throw new ApiError(res.status, res.statusText);
}

export const drafts = {
  list: () => apiFetch<{ drafts: DraftSummary[] }>("/api/drafts"),
  get: (id: string) => apiFetch<Draft>(`/api/drafts/${id}`),
  create: (body: { title: string; idea_id?: string }) =>
    apiFetch<Draft>("/api/drafts", json("POST", body)),
  save: (id: string, body: { title: string; body_md: string; revision: number }) =>
    apiFetch<Draft>(`/api/drafts/${id}`, json("PUT", body)),
  remove: (id: string) => noContent(`/api/drafts/${id}`, { method: "DELETE" }),
  review: (id: string, revision: number, skill_id?: string) =>
    apiFetch<Draft>(`/api/drafts/${id}/review`, json("POST", { revision, skill_id })),
  rewrite: (id: string, noteId: string, revision: number) =>
    apiFetch<Draft>(`/api/drafts/${id}/notes/${noteId}/rewrite`, json("POST", { revision })),
  discard: (id: string, noteId: string) =>
    apiFetch<Draft>(`/api/drafts/${id}/notes/${noteId}/rewrite`, json("DELETE")),
  accept: (id: string, noteId: string, revision: number) =>
    apiFetch<Draft>(`/api/drafts/${id}/notes/${noteId}/accept`, json("POST", { revision })),
  dismiss: (id: string, noteId: string) =>
    apiFetch<Draft>(`/api/drafts/${id}/notes/${noteId}/dismiss`, json("POST", {})),
};

export const editor = {
  get: () => apiFetch<EditorSettings>("/api/editor"),
  instructions: (instructions_md: string) =>
    noContent("/api/editor/instructions", json("PUT", { instructions_md })),
  addRule: (text: string) => apiFetch<Rule>("/api/editor/rules", json("POST", { text })),
  setRule: (id: string, patch: { text?: string; enabled?: boolean }) =>
    apiFetch<Rule>(`/api/editor/rules/${id}`, json("PATCH", patch)),
  removeRule: (id: string) => noContent(`/api/editor/rules/${id}`, { method: "DELETE" }),
  addSample: (body: { title: string; body: string; why: string }) =>
    apiFetch<Sample>("/api/editor/samples", json("POST", body)),
  removeSample: (id: string) => noContent(`/api/editor/samples/${id}`, { method: "DELETE" }),
  addSkill: (body: { name: string; description: string; instructions: string }) =>
    apiFetch<Skill>("/api/editor/skills", json("POST", body)),
  removeSkill: (id: string) => noContent(`/api/editor/skills/${id}`, { method: "DELETE" }),
};
