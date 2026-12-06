import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { type Capture, type Filing, api, dateTime } from "../lib/api";

const NEW = "__new__";

/** Choose where a note goes. Unfiled is always allowed: capture comes first. */
export function FilePicker({
  value,
  onChange,
  label = "File under",
}: {
  value: Filing;
  onChange: (filing: Filing) => void;
  label?: string;
}) {
  const id = useId();
  const ideas = useQuery({ queryKey: ["ideas"], queryFn: api.ideas });
  const choosingNew = value.new_idea_title !== undefined;
  return (
    <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2 text-sm text-muted">
      <label htmlFor={id}>{label}</label>
      <select
        id={id}
        className="min-w-0 max-w-full rounded-md border border-line bg-page px-2 py-1.5 text-ink"
        value={choosingNew ? NEW : (value.idea_id ?? "")}
        onChange={(e) => {
          const v = e.target.value;
          onChange(v === NEW ? { new_idea_title: "" } : v ? { idea_id: v } : {});
        }}
      >
        <option value="">Unfiled</option>
        {ideas.data?.ideas.map((idea) => (
          <option key={idea.id} value={idea.id}>
            {idea.title}
          </option>
        ))}
        <option value={NEW}>New idea…</option>
      </select>
      {choosingNew && (
        <input
          aria-label="New idea title"
          className="min-w-0 flex-1 rounded-md border border-line bg-page px-2 py-1.5 font-serif text-base text-ink"
          placeholder="Name the idea"
          value={value.new_idea_title}
          onChange={(e) => onChange({ new_idea_title: e.target.value })}
        />
      )}
    </div>
  );
}

function filingIsValid(filing: Filing) {
  return filing.new_idea_title === undefined || filing.new_idea_title.trim() !== "";
}

/** The capture box: type, or tap the keyboard's mic to dictate. */
export function CaptureBox({ ideaId }: { ideaId?: string }) {
  const queryClient = useQueryClient();
  const [body, setBody] = useState("");
  const [filing, setFiling] = useState<Filing>(ideaId ? { idea_id: ideaId } : {});
  const save = useMutation({
    mutationFn: () => api.capture(body, filing),
    onSuccess: () => {
      setBody("");
      if (!ideaId) setFiling({});
      queryClient.invalidateQueries();
    },
  });
  const canSave = body.trim() !== "" && filingIsValid(filing) && !save.isPending;
  return (
    <form
      className="rounded-2xl border border-line bg-page p-3 shadow-sm"
      onSubmit={(e) => {
        e.preventDefault();
        if (canSave) save.mutate();
      }}
    >
      <textarea
        aria-label="Note"
        className="block min-h-28 w-full resize-y bg-transparent px-2 py-1 font-serif text-lg leading-relaxed text-ink placeholder:text-faint focus:outline-none"
        placeholder="Type a thought, or tap the keyboard’s mic and say it"
        value={body}
        onChange={(e) => setBody(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && (e.metaKey || e.ctrlKey) && canSave) save.mutate();
        }}
      />
      <div className="mt-2 flex flex-wrap items-center gap-3 border-t border-line px-1 pt-3">
        {ideaId ? (
          <span className="flex-1 text-sm text-muted">Adds a note to this idea</span>
        ) : (
          <FilePicker value={filing} onChange={setFiling} />
        )}
        <button
          type="submit"
          disabled={!canSave}
          className="rounded-full bg-ink px-5 py-2 text-sm font-semibold text-paper disabled:opacity-40"
        >
          {save.isPending ? "Saving…" : "Save note"}
        </button>
      </div>
      {save.isError && (
        <p role="alert" className="mt-2 px-1 text-sm text-red-700">
          {save.error.message}
        </p>
      )}
    </form>
  );
}

/** A note exactly as written. Shown as plain text, never as HTML. */
export function NoteText({ capture }: { capture: Capture }) {
  return (
    <>
      <p className="whitespace-pre-wrap break-words font-serif text-lg leading-relaxed">
        {capture.body_md}
      </p>
      <p className="mt-1 text-xs text-faint">{dateTime(capture.created_at)}</p>
    </>
  );
}

/** An unfiled note, with a control to file it under an idea. */
export function UnfiledNote({ capture }: { capture: Capture }) {
  const queryClient = useQueryClient();
  const [filing, setFiling] = useState<Filing>({});
  const file = useMutation({
    mutationFn: () => api.file(capture.id, filing),
    onSuccess: () => queryClient.invalidateQueries(),
  });
  const ready = (filing.idea_id || filing.new_idea_title?.trim()) && !file.isPending;
  return (
    <li className="border-b border-line py-4 last:border-b-0">
      <NoteText capture={capture} />
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <FilePicker value={filing} onChange={setFiling} label="File under" />
        <button
          type="button"
          disabled={!ready}
          onClick={() => file.mutate()}
          className="rounded-full border border-pencil px-4 py-1.5 text-sm font-semibold text-pencil disabled:opacity-40"
        >
          File
        </button>
      </div>
    </li>
  );
}
