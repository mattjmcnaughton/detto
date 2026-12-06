# Development

## Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- [just](https://just.systems/)
- [Docker](https://www.docker.com/) (for dependencies)
- [Node.js](https://nodejs.org/) 20+ and [pnpm](https://pnpm.io/) (for frontend)

## Setup

```sh
just bootstrap          # backend and frontend dependencies
cp .env.example .env    # matches docker-compose.yml's Postgres
```

## Templates

Scaffolded on 2026-11-29 from the `python-web` (Postgres, product and technical docs) and
`frontend-react` (composed, zustand) Copier templates in
[mattjmcnaughton/templates](https://github.com/mattjmcnaughton/templates) at `72a28b9`,
with the build fixes fond, slate, and shelfmark needed. Slice 1 then brought in the
template fixes from [templates PR #6](https://github.com/mattjmcnaughton/templates/pull/6):
the async Alembic `env.py`, `script.py.mako`, `.env.example` credentials,
`just bootstrap`, and smoke tests in each tier.

## Database

```sh
# Start Postgres
docker compose up -d

# Run migrations
just migrate

# New migration from model changes
uv run alembic revision --autogenerate -m "what changed"
```

After a migration, update `SCHEMA_REVISION` in `src/detto/routers/health.py`:
`/readyz` refuses traffic until the database is at that revision.

Integration tests use a separate database, `TEST_DATABASE_URL` (default
`postgresql+asyncpg://postgres:postgres@localhost:5432/detto_test`), which they
migrate themselves and truncate after every test.

## Running Locally

```sh
# Start both dev servers
just dev

# Or start separately
just dev-be   # Backend at http://localhost:8000
just dev-fe   # Frontend dev server
```

The API will be available at `http://localhost:8000`. Interactive docs at
`http://localhost:8000/docs`, except when `BROWSER_ORIGIN` is a public HTTPS origin.

Every API route needs a signed-in browser session. Sign-in needs an OIDC provider
(Auth0 in production); see the commented settings in `.env.example`.

## Common Tasks

```sh
# Format and lint (backend + frontend)
just fmt-fix
just lint-fix

# Backend only
just fmt-fix-be
just lint-fix-be

# Frontend only
just fmt-fix-fe
just lint-fix-fe

# Type check
just typecheck

# Run tests
just test-unit
just test-all

# Full pre-push check
just gate

# Full check including integration and e2e
just gate-expensive
```

## Testing

Tests are organized by type:

- `tests/unit/` — fast, isolated tests
- `tests/integration/` — tests with real dependencies
- `tests/e2e/` — end-to-end tests

Use `@pytest.mark.external` for tests that hit external services. These run via `just test-external`.

## Deploying

Detto runs on the Amp Box `mattjmcnaughton/apps`; there is no Docker image. See
[Box operations](technical/box-operations.md).
