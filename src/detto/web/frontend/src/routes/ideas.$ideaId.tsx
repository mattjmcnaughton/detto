import { useQuery } from "@tanstack/react-query";
import { Link, createFileRoute } from "@tanstack/react-router";
import { CaptureBox, NoteText } from "../components/capture";
import { api, sessionsLabel } from "../lib/api";

export const Route = createFileRoute("/ideas/$ideaId")({ component: Idea });

function Idea() {
  const { ideaId } = Route.useParams();
  const idea = useQuery({ queryKey: ["idea", ideaId], queryFn: () => api.idea(ideaId) });
  if (idea.isError) {
    return <p className="font-serif text-lg text-muted">That idea isn’t here.</p>;
  }
  if (!idea.data) return null;
  return (
    <>
      <Link to="/" className="text-sm text-muted hover:text-ink">
        ‹ Ideas
      </Link>
      <h1 className="mt-4 font-serif text-4xl leading-tight md:text-5xl">{idea.data.title}</h1>
      <p className="mt-2 text-sm text-faint">{sessionsLabel(idea.data)}</p>
      <div className="mt-6">
        <CaptureBox key={ideaId} ideaId={ideaId} />
      </div>
      <section className="mt-10" aria-labelledby="notes">
        <h2 id="notes" className="text-sm font-medium text-faint">
          Notes, exactly as you wrote them
        </h2>
        <ul className="mt-1">
          {idea.data.captures.map((c) => (
            <li key={c.id} className="border-b border-line py-4 last:border-b-0">
              <NoteText capture={c} />
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
