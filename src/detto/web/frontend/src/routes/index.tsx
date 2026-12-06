import { useQuery } from "@tanstack/react-query";
import { Link, createFileRoute } from "@tanstack/react-router";
import { CaptureBox, UnfiledNote } from "../components/capture";
import { api, sessionsLabel } from "../lib/api";

export const Route = createFileRoute("/")({ component: Ideas });

function Ideas() {
  const ideas = useQuery({ queryKey: ["ideas"], queryFn: api.ideas });
  const unfiled = useQuery({
    queryKey: ["unfiled"],
    queryFn: api.unfiled,
    enabled: !!ideas.data?.unfiled_count,
  });
  return (
    <>
      <h1 className="font-serif text-4xl md:text-5xl">Ideas</h1>
      <p className="mt-2 text-muted">Things you keep coming back to.</p>
      <div className="mt-6">
        <CaptureBox />
      </div>

      {!!ideas.data?.unfiled_count && (
        <section className="mt-10" aria-labelledby="unfiled">
          <h2 id="unfiled" className="text-sm font-medium text-faint">
            Not filed yet
          </h2>
          <ul className="mt-1">
            {unfiled.data?.captures.map((c) => (
              <UnfiledNote key={c.id} capture={c} />
            ))}
          </ul>
        </section>
      )}

      <ul className="mt-10 border-t border-line">
        {ideas.data?.ideas.map((idea) => (
          <li key={idea.id} className="border-b border-line">
            <Link to="/ideas/$ideaId" params={{ ideaId: idea.id }} className="group block py-5">
              <h3 className="font-serif text-2xl leading-snug group-hover:text-pencil">
                {idea.title}
              </h3>
              {idea.summary_md && (
                <p className="mt-1 font-serif italic text-muted">{idea.summary_md}</p>
              )}
              <p className="mt-2 text-sm text-faint">{sessionsLabel(idea)}</p>
            </Link>
          </li>
        ))}
      </ul>
      {ideas.data && ideas.data.ideas.length === 0 && (
        <p className="mt-6 font-serif text-lg text-muted">
          No ideas yet. Save a note above and file it under a new idea, or leave it unfiled for now.
        </p>
      )}
    </>
  );
}
