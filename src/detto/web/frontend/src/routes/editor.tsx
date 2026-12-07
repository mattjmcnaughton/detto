import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { editor } from "../lib/api";

export const Route = createFileRoute("/editor")({ component: Tune });

type Tab = "rules" | "samples" | "skills" | "guide";
const TABS: [Tab, string][] = [
  ["rules", "Rules"],
  ["samples", "Samples"],
  ["skills", "Skills"],
  ["guide", "Guide"],
];
const FROM_EDITOR: Record<Tab, string> = {
  rules:
    "I check every rule that’s on. The first two are locked: I never rewrite your sentences unless you ask, and anything I write stays marked as AI text until you retype it.",
  samples: "I read these for rhythm and word choice only. I never copy sentences from them.",
  skills:
    "A skill is a page of instructions you pick for one pass, like blog-post before a blog review.",
  guide:
    "Your guide is my AGENTS.md: how you write and what you want from me. I follow it unless it conflicts with the locked rules.",
};

const field = "w-full rounded-lg border border-line bg-page px-3 py-2";
const add = "rounded-full bg-ink px-4 py-1.5 text-sm font-semibold text-paper disabled:opacity-40";

function Tune() {
  const [tab, setTab] = useState<Tab>("rules");
  const settings = useQuery({ queryKey: ["editor"], queryFn: editor.get });
  const s = settings.data;
  return (
    <>
      <h1 className="font-serif text-4xl md:text-5xl">Editor</h1>
      <p className="mt-2 text-muted">
        How your editor reads. It follows these the way an agent follows AGENTS.md.
      </p>
      {s && !s.available && (
        <p className="mt-3 text-sm text-red-700">The editor isn’t set up on this server yet.</p>
      )}
      {s?.available && <p className="mt-1 text-xs text-faint">Reading with {s.model}</p>}
      <div className="mt-6 flex gap-5 border-b border-line" role="tablist">
        {TABS.map(([t, label]) => (
          <button
            key={t}
            type="button"
            role="tab"
            aria-selected={tab === t}
            onClick={() => setTab(t)}
            className={`-mb-px border-b-2 py-2 ${tab === t ? "border-ink font-semibold" : "border-transparent text-muted"}`}
          >
            {label}
          </button>
        ))}
      </div>
      <p className="mt-4 font-serif italic text-pencil">{FROM_EDITOR[tab]}</p>
      {s && tab === "rules" && <Rules rules={s.rules} />}
      {s && tab === "samples" && <Samples samples={s.samples} />}
      {s && tab === "skills" && <Skills skills={s.skills} />}
      {s && tab === "guide" && <Guide key={s.instructions_md} initial={s.instructions_md} />}
    </>
  );
}

function useEdit<T>(fn: (arg: T) => Promise<unknown>, after?: () => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      after?.();
      queryClient.invalidateQueries({ queryKey: ["editor"] });
    },
  });
}

function Rules({ rules }: { rules: import("../lib/api").Rule[] }) {
  const [text, setText] = useState("");
  const toggle = useEdit((r: { id: string; enabled: boolean }) =>
    editor.setRule(r.id, { enabled: r.enabled }),
  );
  const remove = useEdit(editor.removeRule);
  const create = useEdit(editor.addRule, () => setText(""));
  return (
    <ul className="mt-2">
      {rules.map((r, i) => (
        <li key={r.id ?? i} className="flex items-start gap-3 border-b border-line py-3">
          <span
            className={`flex-1 font-serif text-[17px] ${r.enabled ? "" : "text-faint line-through"}`}
          >
            {r.text}
          </span>
          {r.locked || !r.id ? (
            <span className="mt-1 text-xs text-faint">Always on</span>
          ) : (
            <>
              <button
                type="button"
                role="switch"
                aria-checked={r.enabled}
                aria-label={`Rule: ${r.text}`}
                onClick={() => r.id && toggle.mutate({ id: r.id, enabled: !r.enabled })}
                className={`relative mt-1 h-[18px] w-[30px] shrink-0 rounded-full ${r.enabled ? "bg-pencil" : "bg-faint"}`}
              >
                <span
                  className={`absolute top-0.5 h-3.5 w-3.5 rounded-full bg-white transition-transform ${r.enabled ? "left-0.5 translate-x-3" : "left-0.5"}`}
                />
              </button>
              <button
                type="button"
                aria-label="Remove rule"
                className="mt-0.5 text-faint hover:text-ink"
                onClick={() => r.id && remove.mutate(r.id)}
              >
                ×
              </button>
            </>
          )}
        </li>
      ))}
      <li className="flex gap-2 py-3">
        <input
          aria-label="New rule"
          className={`${field} font-serif`}
          placeholder="Add a rule, such as “Flag any sentence over 30 words.”"
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <button
          type="button"
          className={add}
          disabled={!text.trim()}
          onClick={() => create.mutate(text)}
        >
          Add
        </button>
      </li>
    </ul>
  );
}

function Samples({ samples }: { samples: import("../lib/api").Sample[] }) {
  const empty = { title: "", body: "", why: "" };
  const [draft, setDraft] = useState(empty);
  const remove = useEdit(editor.removeSample);
  const create = useEdit(editor.addSample, () => setDraft(empty));
  return (
    <>
      <ul className="mt-2">
        {samples.map((s) => (
          <li key={s.id} className="flex gap-3 border-b border-line py-3">
            <div className="min-w-0 flex-1">
              <p className="font-serif text-lg">{s.title}</p>
              {s.why && <p className="text-sm text-muted">{s.why}</p>}
              <p className="mt-1 line-clamp-2 text-sm text-faint">{s.body}</p>
            </div>
            <button
              type="button"
              aria-label="Remove sample"
              className="text-faint"
              onClick={() => remove.mutate(s.id)}
            >
              ×
            </button>
          </li>
        ))}
      </ul>
      <div className="mt-4 space-y-2">
        <input
          aria-label="Sample title"
          className={field}
          placeholder="Title, such as a post of yours"
          value={draft.title}
          onChange={(e) => setDraft({ ...draft, title: e.target.value })}
        />
        <input
          aria-label="Why you like it"
          className={field}
          placeholder="Why you like it (optional)"
          value={draft.why}
          onChange={(e) => setDraft({ ...draft, why: e.target.value })}
        />
        <textarea
          aria-label="Sample text"
          className={`${field} min-h-28 font-serif`}
          placeholder="Paste the writing"
          value={draft.body}
          onChange={(e) => setDraft({ ...draft, body: e.target.value })}
        />
        <button
          type="button"
          className={add}
          disabled={!draft.title.trim() || !draft.body.trim()}
          onClick={() => create.mutate(draft)}
        >
          Add sample
        </button>
      </div>
    </>
  );
}

function Skills({ skills }: { skills: import("../lib/api").Skill[] }) {
  const empty = { name: "", description: "", instructions: "" };
  const [draft, setDraft] = useState(empty);
  const remove = useEdit(editor.removeSkill);
  const create = useEdit(editor.addSkill, () => setDraft(empty));
  return (
    <>
      <ul className="mt-2">
        {skills.map((s) => (
          <li key={s.id} className="flex gap-3 border-b border-line py-3">
            <details className="min-w-0 flex-1">
              <summary className="cursor-pointer">
                <span className="font-mono text-sm font-semibold">{s.name}</span>
                {s.description && <span className="ml-2 text-sm text-muted">{s.description}</span>}
              </summary>
              <p className="mt-2 whitespace-pre-wrap text-sm text-muted">{s.instructions}</p>
            </details>
            <button
              type="button"
              aria-label="Remove skill"
              className="self-start text-faint"
              onClick={() => remove.mutate(s.id)}
            >
              ×
            </button>
          </li>
        ))}
      </ul>
      <div className="mt-4 space-y-2">
        <input
          aria-label="Skill name"
          className={`${field} font-mono text-sm`}
          placeholder="name, such as x-thread"
          value={draft.name}
          onChange={(e) => setDraft({ ...draft, name: e.target.value })}
        />
        <input
          aria-label="When to use"
          className={field}
          placeholder="When to use it"
          value={draft.description}
          onChange={(e) => setDraft({ ...draft, description: e.target.value })}
        />
        <textarea
          aria-label="Skill instructions"
          className={`${field} min-h-28`}
          placeholder="What the editor should look for on this pass"
          value={draft.instructions}
          onChange={(e) => setDraft({ ...draft, instructions: e.target.value })}
        />
        <button
          type="button"
          className={add}
          disabled={!draft.name.trim() || !draft.instructions.trim()}
          onClick={() => create.mutate(draft)}
        >
          Add skill
        </button>
      </div>
    </>
  );
}

function Guide({ initial }: { initial: string }) {
  const [text, setText] = useState(initial);
  const save = useEdit(editor.instructions);
  return (
    <div className="mt-3">
      <textarea
        aria-label="Your guide for the editor"
        className={`${field} min-h-64 font-mono text-sm`}
        placeholder={
          "# How I write\n\nI write for engineers who build things. Plain words, first person, short paragraphs."
        }
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      <div className="mt-2 flex items-center gap-3">
        <button
          type="button"
          className={add}
          disabled={text === initial || save.isPending}
          onClick={() => save.mutate(text)}
        >
          Save guide
        </button>
        {save.isSuccess && text === initial && <span className="text-sm text-faint">Saved</span>}
      </div>
    </div>
  );
}
