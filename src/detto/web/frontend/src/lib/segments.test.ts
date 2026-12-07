import { describe, expect, it } from "vitest";
import type { EditorNote } from "./api";
import { segments } from "./segments";

const note = (number: number, start: number | null, end: number | null): EditorNote => ({
  id: `n${number}`,
  number,
  kind: "flag",
  text: "",
  quote: "",
  your_line: null,
  suggestion: null,
  start,
  end,
});

describe("segments", () => {
  it("splits on sources and notes, numbering a note at its last run", () => {
    const body = "I said this. AI wrote this.";
    const spans = [
      { start: 0, end: 13, source: "said" as const },
      { start: 13, end: 27, source: "ai" as const },
    ];
    // The note crosses the said/ai boundary, so it spans two runs.
    const out = segments(body, spans, [note(1, 7, 20), note(2, null, null)]);
    expect(out.map((s) => [s.text, s.source, s.note?.number ?? 0, s.noteEnd])).toEqual([
      ["I said ", "said", 0, false],
      ["this. ", "said", 1, false],
      ["AI wrot", "ai", 1, true],
      ["e this.", "ai", 0, false],
    ]);
    expect(out.map((s) => s.text).join("")).toBe(body);
  });

  it("gives overlapping text to the lower-numbered note", () => {
    const out = segments(
      "abcdef",
      [{ start: 0, end: 6, source: "typed" }],
      [note(2, 0, 4), note(1, 2, 6)],
    );
    expect(out.map((s) => [s.text, s.note?.number])).toEqual([
      ["ab", 2],
      ["cd", 1],
      ["ef", 1],
    ]);
  });
});
