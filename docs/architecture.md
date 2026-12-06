# Architecture

## Overview

detto is a Python web application using FastAPI for the backend and a React frontend.

## Project Structure

```
src/detto/
  app.py               # FastAPI app factory
  config.py            # Pydantic-settings config from env vars
  logging.py           # structlog setup
  routers/             # HTTP endpoint definitions
    health.py          # /healthz, /readyz
  controllers/         # Request orchestration
  services/            # Business logic
  dtos/                # Pydantic request/response models
  web/                 # Frontend integration
    serve.py           # Static file serving for production
    frontend/          # React frontend
  db.py                # Async engine/session factory
  models/              # SQLAlchemy async models
  repositories/        # Data access layer
tests/
  unit/                # Fast, isolated unit tests
  integration/         # Tests with real dependencies
  e2e/                 # End-to-end tests
```

## Layering

```
routers (HTTP endpoints, parse requests into DTOs, the signed-in-user dependency)
  -> services (business logic and queries, each scoped to one User)
    -> models (SQLAlchemy)
```

`controllers/` and `repositories/` are empty: add them when a service grows enough
orchestration or shared queries to need them. DTOs (Pydantic models) are used at the
router level for API I/O and are always separate from database models.

## Data

Postgres (Neon in production) is the source of truth. Every record a person writes
has a `user_id`: Detto starts with one author but is built for several.

| Table | Holds |
| ----- | ----- |
| `app_user` | One person, keyed by OIDC issuer and subject |
| `browser_session`, `login_transaction` | Sign-in state, digests only |
| `idea` | Something the author keeps coming back to; `summary_md` is Markdown |
| `capture` | One typed or dictated note, Markdown, exactly as written; `idea_id` null means unfiled |

Notes are shown as plain text, never rendered as HTML. When rendering Markdown is
needed, it goes through one sanitizing renderer, as in aleph.

Voice comes from the phone keyboard's dictation into the capture box, as in accanto.
Detto does not record or store audio.

## Frontend

The frontend lives in `src/detto/web/frontend/`. In development, the frontend dev server runs independently with API proxying. In production, built static files are served by FastAPI via `web/serve.py`.

## Toolchain

| Tool | Purpose |
| ---- | ------- |
| uv | Package management, virtual environments |
| hatchling | Build backend |
| ruff | Formatting and linting |
| ty | Type checking |
| pytest | Testing |
| FastAPI | Async web framework |
| uvicorn | ASGI server |
| structlog | Structured logging |
| pydantic-settings | Configuration |
| pnpm | Frontend package management |
| SQLAlchemy | Async ORM |
| Alembic | Database migrations |

## Conventions

- All configuration is in `pyproject.toml`.
- Version is the single source of truth in `pyproject.toml`, read via `importlib.metadata`.
- `py.typed` marker enables downstream type checking (PEP 561).
- Health endpoints are always available at `/healthz` and `/readyz`.
- Just targets have `-be`/`-fe` variants for backend/frontend (e.g. `just fmt-be`, `just fmt-fe`).
