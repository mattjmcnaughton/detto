import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, createFileRoute } from "@tanstack/react-router";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ApiError, type Draft, type EditorNote, drafts, editor } from "../lib/api";
import { segments } from "../lib/segments";

export const Route = createFileRoute("/drafts/$draftId")({ component: DraftPage });

const KIND: Record<EditorNote["kind"], string> = {
  flag: "Flag",
  question: "Question",
  keep: "Keep",
  your_words: "Your words",
};
const DISMISS: Record<EditorNote["kind"], string> = {
  flag: "Dismiss",
  question: "I’ll fix it",
  keep: "Got it",
  your_words: "Dismiss",
};

function DraftPage() {
  const { draftId } = Route.useParams();
  const draft = useQuery({
    queryKey: ["draft", draftId],
    queryFn: () => drafts.get(draftId),
    staleTime: Number.POSITIVE_INFINITY,
  });
  if (draft.isError) {
    return <p className="p-8 font-serif text-lg text-muted">That draft isn’t here.</p>;
  }
  if (!draft.data) return null;
  return <Desk key={draftId} initial={draft.data} />;
}

/** Grow a textarea with its text, so the page scrolls rather than the box. */
function useAutoHeight(value: string) {
  const ref = useRef<HTMLTextAreaElement>(null);
  // biome-ignore lint/correctness/useExhaustiveDependencies: resize whenever the text changes.
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [value]);
  return ref;
}

type Status = "saved" | "saving" | "conflict" | "error";

/** Write and Edit: two modes of the same draft, one switch apart. */
function Desk({ initial }: { initial: Draft }) {
  const queryClient = useQueryClient();
  const id = initial.id;
  const [mode, setMode] = useState<"write" | "edit">(initial.notes.length ? "edit" : "write");
  const [title, setTitle] = useState(initial.title);
  const [body, setBody] = useState(initial.body_md);
  const [status, setStatus] = useState<Status>("saved");
  const server = useQuery({
    queryKey: ["draft", id],
    queryFn: () => drafts.get(id),
    initialData: initial,
    staleTime: Number.POSITIVE_INFINITY,
  }).data;

  // One save at a time, always against the latest revision; edits made while
  // a save is in flight go in the next one.
  const revision = useRef(initial.revision);
  const pending = useRef<{ title: string; body_md: string } | null>(null);
  const inFlight = useRef<Promise<void> | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const adopt = useCallback(
    (d: Draft, replaceText: boolean) => {
      revision.current = d.revision;
      queryClient.setQueryData(["draft", id], d);
      queryClient.invalidateQueries({ queryKey: ["drafts"] });
      if (replaceText) {
        setTitle(d.title);
        setBody(d.body_md);
      }
    },
    [id, queryClient],
  );

  const flush = useCallback(async (): Promise<void> => {
    clearTimeout(timer.current);
    if (inFlight.current) await inFlight.current;
    const next = pending.current;
    if (!next) return;
    pending.current = null;
    setStatus("saving");
    inFlight.current = (async () => {
      try {
        adopt(await drafts.save(id, { ...next, revision: revision.current }), false);
        setStatus(pending.current ? "saving" : "saved");
      } catch (e) {
        setStatus(e instanceof ApiError && e.status === 409 ? "conflict" : "error");
      } finally {
        inFlight.current = null;
      }
    })();
    await inFlight.current;
    if (pending.current) await flush();
  }, [adopt, id]);

  const change = (next: { title: string; body_md: string }) => {
    setTitle(next.title);
    setBody(next.body_md);
    if (!next.title.trim()) return;
    pending.current = next;
    setStatus("saving");
    clearTimeout(timer.current);
    timer.current = setTimeout(flush, 700);
  };

  useEffect(() => {
    const leave = () => void flush();
    window.addEventListener("pagehide", leave);
    return () => {
      window.removeEventListener("pagehide", leave);
      void flush();
    };
  }, [flush]);

  const switchTo = async (next: "write" | "edit") => {
    if (next === "edit") await flush();
    setMode(next);
  };

  const words = body.split(/\s+/).filter(Boolean).length;
  const titleRef = useAutoHeight(title);
  const bodyRef = useAutoHeight(body);
  return (
    <div className="min-h-dvh">
      <Bar
        mode={mode}
        onMode={switchTo}
        draft={server}
        flush={flush}
        revision={revision}
        adopt={adopt}
      />
      {status === "conflict" && (
        <p role="alert" className="mx-auto mt-3 max-w-2xl px-5 text-sm text-red-700">
          This draft changed in another window.{" "}
          <button type="button" className="underline" onClick={() => window.location.reload()}>
            Reload it
          </button>{" "}
          before writing more.
        </p>
      )}
      {mode === "write" ? (
        <main className="mx-auto max-w-2xl px-5 pb-24 pt-8 md:pt-14">
          <textarea
            ref={titleRef}
            aria-label="Title"
            rows={1}
            className="block w-full resize-none bg-transparent font-serif text-3xl leading-tight focus:outline-none md:text-4xl"
            value={title}
            onChange={(e) => change({ title: e.target.value.replace(/\n/g, " "), body_md: body })}
          />
          <textarea
            ref={bodyRef}
            aria-label="Draft"
            className="mt-6 block min-h-[65vh] w-full resize-none bg-transparent font-serif text-[19px] leading-[1.65] caret-pencil placeholder:text-faint focus:outline-none"
            placeholder="Write."
            value={body}
            onChange={(e) => change({ title, body_md: e.target.value })}
          />
          <p className="fixed bottom-3 left-3 rounded-full bg-paper px-3 py-1 text-xs text-faint">
            {words} words,{" "}
            {status === "saving" ? "saving…" : status === "saved" ? "saved" : "not saved"}
            {server.ai_chars > 0 && <span className="text-ai"> · AI text is marked in Edit</span>}
          </p>
        </main>
      ) : (
        <EditView draft={server} revision={revision} adopt={adopt} />
      )}
    </div>
  );
}

function Bar({
  mode,
  onMode,
  draft,
  flush,
  revision,
  adopt,
}: {
  mode: "write" | "edit";
  onMode: (m: "write" | "edit") => void;
  draft: Draft;
  flush: () => Promise<void>;
  revision: React.MutableRefObject<number>;
  adopt: (d: Draft, replaceText: boolean) => void;
}) {
  const settings = useQuery({
    queryKey: ["editor"],
    queryFn: editor.get,
    enabled: mode === "edit",
  });
  const [skill, setSkill] = useState("");
  const review = useMutation({
    mutationFn: async () => {
      await flush();
      return drafts.review(draft.id, revision.current, skill || undefined);
    },
    onSuccess: (d) => adopt(d, false),
  });
  const rules = settings.data?.rules.filter((r) => r.enabled).length ?? 0;
  const aiPassages = draft.spans.filter((s) => s.source === "ai").length;
  return (
    <div
      className={`sticky top-0 z-10 flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2.5 pt-[max(0.625rem,env(safe-area-inset-top))] text-xs text-faint ${
        mode === "edit"
          ? "border-b border-line bg-paper"
          : "opacity-60 focus-within:opacity-100 hover:opacity-100"
      }`}
    >
      <Link
        to="/drafts"
        aria-label="Close draft"
        className="text-lg leading-none text-muted hover:text-ink"
      >
        ×
      </Link>
      {mode === "edit" && (
        <>
          <label className="flex items-center gap-1.5">
            <span className="hidden sm:inline">Editor reads with</span>
            <select
              aria-label="Skill for this pass"
              className="rounded-md border border-line bg-page px-1.5 py-1 text-muted"
              value={skill}
              onChange={(e) => setSkill(e.target.value)}
            >
              <option value="">no skill</option>
              {settings.data?.skills.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
            <span className="hidden sm:inline">and {rules} rules</span>
          </label>
          <button
            type="button"
            disabled={review.isPending || settings.data?.available === false}
            onClick={() => review.mutate()}
            className="rounded-full bg-pencil px-3.5 py-1.5 font-semibold text-white disabled:opacity-50"
          >
            {review.isPending ? "Reading…" : draft.reviewed ? "Read it again" : "Ask the editor"}
          </button>
        </>
      )}
      <span className="flex-1" />
      {mode === "edit" && (
        <span>
          <b className="font-medium text-muted">{draft.notes.length} notes</b>
          {aiPassages > 0 && (
            <>
              , <b className="font-medium text-ai">{aiPassages} AI</b>
            </>
          )}
        </span>
      )}
      <fieldset
        className="m-0 inline-flex rounded-full border-0 bg-[#e7eae3] p-0.5"
        aria-label="Mode"
      >
        {(["write", "edit"] as const).map((m) => (
          <button
            key={m}
            type="button"
            aria-pressed={mode === m}
            onClick={() => onMode(m)}
            className={`rounded-full px-3 py-1 ${mode === m ? "bg-page font-semibold text-ink shadow-[0_0_0_1px_#dce1da]" : "text-muted"}`}
          >
            {m === "write" ? "Write" : "Edit"}
          </button>
        ))}
      </fieldset>
      {(review.isError || settings.data?.available === false) && (
        <p role="alert" className="w-full text-red-700">
          {review.isError ? review.error.message : "The editor isn’t set up yet."}
        </p>
      )}
    </div>
  );
}

function EditView({
  draft,
  revision,
  adopt,
}: {
  draft: Draft;
  revision: React.MutableRefObject<number>;
  adopt: (d: Draft, replaceText: boolean) => void;
}) {
  const [selected, setSelected] = useState<string | null>(draft.notes[0]?.id ?? null);
  const notes = draft.notes;
  const current = notes.find((n) => n.id === selected) ?? notes[0] ?? null;
  const step = useCallback(
    (by: number) => {
      if (!notes.length) return;
      const at = Math.max(
        0,
        notes.findIndex((n) => n.id === current?.id),
      );
      setSelected(notes[(at + by + notes.length) % notes.length].id);
    },
    [notes, current],
  );
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input,textarea,select")) return;
      if (e.key === "j") step(1);
      if (e.key === "k") step(-1);
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [step]);

  const act = useMutation({
    mutationFn: ({ note, action }: { note: EditorNote; action: Action }) => {
      if (action === "accept") return drafts.accept(draft.id, note.id, revision.current);
      if (action === "rewrite") return drafts.rewrite(draft.id, note.id, revision.current);
      if (action === "discard") return drafts.discard(draft.id, note.id);
      return drafts.dismiss(draft.id, note.id);
    },
    onSuccess: (d, { note, action }) => {
      adopt(d, action === "accept");
      if (action === "accept" || action === "dismiss") {
        const after = d.notes.find((n) => n.number > note.number) ?? d.notes[0];
        setSelected(after?.id ?? null);
      }
    },
  });
  const card = (note: EditorNote, open: boolean) => (
    <NoteCard
      key={note.id}
      note={note}
      open={open}
      busy={act.isPending}
      onSelect={() => setSelected(note.id)}
      onAction={(action) => act.mutate({ note, action })}
    />
  );

  return (
    <div className="mx-auto grid max-w-6xl gap-8 px-5 md:grid-cols-[minmax(0,1fr)_340px] md:px-10">
      <article className="pb-[45vh] pt-8 md:pb-24 md:pt-14">
        <h1 className="mb-6 font-serif text-3xl leading-tight md:text-4xl">{draft.title}</h1>
        <div className="whitespace-pre-wrap break-words font-serif text-[19px] leading-[1.65]">
          {segments(draft.body_md, draft.spans, notes).map((s, i) => {
            const text =
              s.source === "ai" ? (
                <ins
                  title="AI-written. Retype it to make it yours."
                  className="rounded-sm bg-ai-wash px-0.5 font-mono text-[0.84em] text-ai no-underline outline-dashed outline-1 outline-ai/60"
                >
                  {s.text}
                </ins>
              ) : (
                s.text
              );
            if (!s.note) return <span key={`${i}-${s.text.length}`}>{text}</span>;
            const on = s.note.id === current?.id;
            const note = s.note;
            return (
              // biome-ignore lint/a11y/useKeyWithClickEvents: notes are reachable from the margin list and with j and k.
              <mark
                key={`${i}-${note.id}`}
                onClick={() => setSelected(note.id)}
                className={`cursor-pointer border-b-2 bg-transparent text-inherit ${
                  note.kind === "your_words" ? "border-said" : "border-pencil"
                } ${note.kind === "question" ? "border-dotted" : ""} ${
                  on ? (note.kind === "your_words" ? "bg-said-wash" : "bg-pencil-wash") : ""
                }`}
              >
                {text}
                {s.noteEnd && (
                  <sup
                    className={`ml-0.5 font-sans text-[11px] font-semibold ${note.kind === "your_words" ? "text-said" : "text-pencil"}`}
                  >
                    {note.number}
                  </sup>
                )}
              </mark>
            );
          })}
        </div>
      </article>

      <aside className="hidden pt-14 md:block" aria-label="Editor’s notes">
        {notes.length ? (
          notes.map((n) => card(n, n.id === current?.id))
        ) : (
          <EmptyNotes draft={draft} />
        )}
        {act.isError && (
          <p role="alert" className="mt-2 text-sm text-red-700">
            {act.error.message}
          </p>
        )}
      </aside>

      <section
        aria-label="Editor’s note"
        className="fixed inset-x-0 bottom-0 z-10 max-h-[45vh] overflow-y-auto rounded-t-2xl bg-page px-5 pb-[max(1rem,env(safe-area-inset-bottom))] pt-3 shadow-[0_-8px_30px_-12px_rgb(20_30_60/0.35)] md:hidden"
      >
        <div className="mx-auto mb-2 h-1 w-9 rounded-full bg-line" />
        {current ? (
          <>
            {card(current, true)}
            <div className="mt-2 flex items-center gap-2 text-xs text-faint">
              <button
                type="button"
                aria-label="Previous note"
                className="px-2 py-1 text-base"
                onClick={() => step(-1)}
              >
                ‹
              </button>
              <button
                type="button"
                aria-label="Next note"
                className="px-2 py-1 text-base"
                onClick={() => step(1)}
              >
                ›
              </button>
              <span>
                {notes.indexOf(current) + 1} of {notes.length} notes
              </span>
            </div>
          </>
        ) : (
          <EmptyNotes draft={draft} />
        )}
        {act.isError && (
          <p role="alert" className="mt-2 text-sm text-red-700">
            {act.error.message}
          </p>
        )}
      </section>
    </div>
  );
}

function EmptyNotes({ draft }: { draft: Draft }) {
  return (
    <p className="px-3 py-2 font-serif text-base italic text-muted">
      {draft.reviewed
        ? "No open notes. The editor never changes your text; only what you accept goes in."
        : "Ask the editor to read this draft. It leaves notes here and never rewrites your words."}
    </p>
  );
}

type Action = "accept" | "rewrite" | "discard" | "dismiss";

function NoteCard({
  note,
  open,
  busy,
  onSelect,
  onAction,
}: {
  note: EditorNote;
  open: boolean;
  busy: boolean;
  onSelect: () => void;
  onAction: (a: Action) => void;
}) {
  const color = note.kind === "your_words" ? "text-said" : "text-pencil";
  const detached = note.start === null;
  const head = (
    <span className={`mb-1 flex items-center gap-2 font-semibold ${color}`}>
      <span className="grid h-[18px] w-[18px] place-items-center rounded-full text-[11px] shadow-[inset_0_0_0_1.5px_currentColor]">
        {note.number}
      </span>
      {KIND[note.kind]}
    </span>
  );
  if (!open) {
    return (
      <button
        type="button"
        onClick={onSelect}
        className="mb-1.5 block w-full rounded-xl px-3 py-2.5 text-left text-[13px] leading-normal text-muted hover:bg-page"
      >
        {head}
        <span className="line-clamp-2">{note.text}</span>
      </button>
    );
  }
  const button = "rounded-full px-3.5 py-1.5 text-xs font-semibold disabled:opacity-50";
  return (
    <div className="mb-1.5 rounded-xl bg-page px-3 py-3 text-[14px] leading-normal shadow-[0_0_0_1px_#dce1da,0_6px_18px_-10px_rgb(20_30_60/0.35)] md:text-[13px]">
      {head}
      <p>{note.text}</p>
      {detached && (
        <p className="mt-1 text-xs italic text-faint">
          You’ve changed the passage this note was on.
        </p>
      )}
      {note.your_line && (
        <blockquote className="mt-2 font-serif text-base italic">“{note.your_line}”</blockquote>
      )}
      {note.suggestion && (
        <div className="mt-3 rounded-md bg-ai-wash p-2.5 font-mono text-xs leading-relaxed text-ai outline-dashed outline-1 outline-ai">
          <span className="mb-1 block font-sans text-[11px] font-semibold">
            AI-written, on request
          </span>
          {note.suggestion}
        </div>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        {note.suggestion ? (
          <>
            <button
              type="button"
              disabled={busy || detached}
              onClick={() => onAction("accept")}
              className={`${button} bg-ai text-white`}
            >
              Keep, marked as AI
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => onAction("discard")}
              className={`${button} border border-line text-muted`}
            >
              Discard
            </button>
          </>
        ) : (
          <>
            {note.kind === "your_words" && note.your_line && (
              <button
                type="button"
                disabled={busy || detached}
                onClick={() => onAction("accept")}
                className={`${button} bg-said text-white`}
              >
                Use my line instead
              </button>
            )}
            {note.kind === "flag" && (
              <button
                type="button"
                disabled={busy || detached}
                onClick={() => onAction("rewrite")}
                className={`${button} border border-line text-muted`}
              >
                Ask for a rewrite
              </button>
            )}
            <button
              type="button"
              disabled={busy}
              onClick={() => onAction("dismiss")}
              className={`${button} border border-line text-muted`}
            >
              {DISMISS[note.kind]}
            </button>
          </>
        )}
      </div>
    </div>
  );
}
