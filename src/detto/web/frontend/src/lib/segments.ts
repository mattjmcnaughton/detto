import type { EditorNote, Source, Span } from "./api";

export type Segment = { text: string; source: Source; note: EditorNote | null; noteEnd: boolean };

/**
 * Split a draft into runs that share a source and a note, for the Edit view.
 * Where notes overlap, the lower-numbered note marks the text. `noteEnd` marks
 * the last run of a note, where its number goes.
 */
export function segments(body: string, spans: Span[], notes: EditorNote[]): Segment[] {
  const placed = notes
    .filter(
      (n): n is EditorNote & { start: number; end: number } => n.start !== null && n.end !== null,
    )
    .sort((a, b) => a.number - b.number);
  const cuts = new Set([0, body.length]);
  for (const s of spans) cuts.add(s.start).add(s.end);
  for (const n of placed) cuts.add(n.start).add(n.end);
  const points = [...cuts].filter((c) => c >= 0 && c <= body.length).sort((a, b) => a - b);
  const out: Segment[] = [];
  for (let i = 0; i < points.length - 1; i++) {
    const [from, to] = [points[i], points[i + 1]];
    if (from === to) continue;
    const source = spans.find((s) => s.start <= from && from < s.end)?.source ?? "typed";
    const note = placed.find((n) => n.start <= from && from < n.end) ?? null;
    out.push({
      text: body.slice(from, to),
      source,
      note,
      noteEnd: note !== null && note.end === to,
    });
  }
  return out;
}
