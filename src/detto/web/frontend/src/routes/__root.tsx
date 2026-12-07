import { useMutation, useQuery } from "@tanstack/react-query";
import { Link, Outlet, createRootRoute, useRouterState } from "@tanstack/react-router";
import { ApiError, api, setCsrfToken } from "../lib/api";

export const Route = createRootRoute({ component: Root });

function Root() {
  const session = useQuery({
    queryKey: ["session"],
    queryFn: async () => {
      const s = await api.session();
      setCsrfToken(s.csrf_token);
      return s;
    },
    retry: false,
    staleTime: Number.POSITIVE_INFINITY,
  });
  if (session.isPending) return null;
  if (session.error instanceof ApiError && session.error.status === 401) return <SignIn />;
  if (session.isError) {
    return (
      <main className="p-8 font-serif text-lg">
        Detto can’t reach its server right now. Try again in a moment.
      </main>
    );
  }
  return <Shell email={session.data.email} />;
}

function Wordmark() {
  return <span className="font-serif text-3xl italic tracking-tight">Detto</span>;
}

function SignIn() {
  const refused = new URLSearchParams(window.location.search).has("refused");
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-6 p-8 text-center">
      <img src="/icons/icon.svg" alt="" className="h-20 w-20 rounded-2xl shadow-sm" />
      <Wordmark />
      <p className="max-w-sm font-serif text-lg text-muted">
        Say it, keep it, and write it in your own voice.
      </p>
      {refused && (
        <p role="alert" className="max-w-sm text-sm text-red-700">
          That account isn’t invited to Detto yet.
        </p>
      )}
      <a
        href="/api/auth/login"
        className="rounded-full bg-ink px-6 py-2.5 text-sm font-semibold text-paper"
      >
        Sign in
      </a>
    </main>
  );
}

const NAV = [
  ["/", "Ideas"],
  ["/drafts", "Drafts"],
  ["/editor", "Editor"],
] as const;

function Shell({ email }: { email: string }) {
  // A draft is lock-in mode: the page and its own bar, nothing else.
  const focused = useRouterState({
    select: (s) => s.matches.some((m) => m.routeId === "/drafts/$draftId"),
  });
  if (focused) return <Outlet />;
  return <Chrome email={email} />;
}

function Chrome({ email }: { email: string }) {
  const ideas = useQuery({ queryKey: ["ideas"], queryFn: api.ideas });
  const logout = useMutation({
    mutationFn: api.logout,
    onSettled: () => window.location.assign("/"),
  });
  return (
    <div className="min-h-dvh md:flex">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-line px-5 py-7 md:flex">
        <Link to="/" className="px-2">
          <Wordmark />
        </Link>
        <nav className="mt-8 space-y-0.5">
          {NAV.map(([to, label]) => (
            <Link
              key={to}
              to={to}
              className="block rounded-lg px-3 py-2 font-medium"
              activeProps={{ className: "bg-[#e6e9e2]" }}
              activeOptions={{ exact: to === "/" }}
            >
              {label}
            </Link>
          ))}
        </nav>
        {!!ideas.data?.ideas.length && (
          <div className="mt-8">
            <p className="px-3 text-sm text-faint">Coming back to</p>
            <ul className="mt-2 space-y-1">
              {ideas.data.ideas.slice(0, 5).map((idea) => (
                <li key={idea.id}>
                  <Link
                    to="/ideas/$ideaId"
                    params={{ ideaId: idea.id }}
                    className="block rounded-lg px-3 py-1.5 font-serif text-muted hover:text-ink"
                    activeProps={{ className: "text-ink" }}
                  >
                    {idea.title}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        )}
        <div className="mt-auto px-3 text-xs text-faint">
          <p className="truncate">{email}</p>
          <button type="button" className="mt-1 underline" onClick={() => logout.mutate()}>
            Sign out
          </button>
        </div>
      </aside>
      <header className="flex items-center justify-between px-5 pt-[max(1rem,env(safe-area-inset-top))] md:hidden">
        <Link to="/">
          <Wordmark />
        </Link>
        <nav className="flex items-center gap-4 text-sm text-muted">
          {NAV.slice(1).map(([to, label]) => (
            <Link key={to} to={to} activeProps={{ className: "text-ink font-semibold" }}>
              {label}
            </Link>
          ))}
          <button type="button" className="text-xs text-faint" onClick={() => logout.mutate()}>
            Sign out
          </button>
        </nav>
      </header>
      <main className="mx-auto w-full max-w-2xl flex-1 px-5 pb-16 pt-6 md:px-10 md:pt-14">
        <Outlet />
      </main>
    </div>
  );
}
