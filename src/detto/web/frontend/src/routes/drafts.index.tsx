import { useMutation, useQuery } from "@tanstack/react-query";
import { Link, createFileRoute, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { drafts, shortDate } from "../lib/api";

export const Route = createFileRoute("/drafts/")({ component: Drafts });

function Drafts() {
  const list = useQuery({ queryKey: ["drafts"], queryFn: drafts.list });
  const navigate = useNavigate();
  const [title, setTitle] = useState("");
  const create = useMutation({
    mutationFn: () => drafts.create({ title: title.trim() }),
    onSuccess: (d) => navigate({ to: "/drafts/$draftId", params: { draftId: d.id } }),
  });
  return (
    <>
      <h1 className="font-serif text-4xl md:text-5xl">Drafts</h1>
      <p className="mt-2 text-muted">Write alone with the page, then let the editor read it.</p>
      <form
        className="mt-6 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (title.trim()) create.mutate();
        }}
      >
        <input
          aria-label="New draft title"
          className="min-w-0 flex-1 rounded-full border border-line bg-page px-4 py-2 font-serif text-lg"
          placeholder="Title a new draft"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
        <button
          type="submit"
          disabled={!title.trim() || create.isPending}
          className="rounded-full bg-ink px-5 py-2 text-sm font-semibold text-paper disabled:opacity-40"
        >
          Start
        </button>
      </form>
      <p className="mt-2 text-sm text-faint">
        Or open an idea and start a draft from what you said.
      </p>
      <ul className="mt-8 border-t border-line">
        {list.data?.drafts.map((d) => (
          <li key={d.id} className="border-b border-line">
            <Link to="/drafts/$draftId" params={{ draftId: d.id }} className="group block py-5">
              <h2 className="font-serif text-2xl leading-snug group-hover:text-pencil">
                {d.title}
              </h2>
              <p className="mt-1 text-sm text-faint">
                {d.words} words, edited {shortDate(d.updated_at)}
                {d.reviewed && " · editor has read it"}
                {d.ai_chars > 0 && <span className="text-ai"> · has AI text</span>}
              </p>
            </Link>
          </li>
        ))}
      </ul>
      {list.data && list.data.drafts.length === 0 && (
        <p className="mt-6 font-serif text-lg text-muted">No drafts yet.</p>
      )}
    </>
  );
}
