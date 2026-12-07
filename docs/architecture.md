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
| `draft` | Markdown body, provenance `spans` (typed, said, ai), `revision`, and `reviewed_at` for the attribution rule |
| `editor_note` | A margin note: kind, text, text-quote anchor (quote, prefix, suffix), the author's line or a requested suggestion |
| `editor_profile`, `editor_rule`, `writing_sample`, `editor_skill` | Tuning the editor; the two locked rules live in code |

Notes are shown as plain text, never rendered as HTML. When rendering Markdown is
needed, it goes through one sanitizing renderer, as in aleph.

Voice comes from the phone keyboard's dictation into the capture box, as in accanto.
Detto does not record or store audio.

## The editor

`agents/editor.py` holds two tool-less pydantic-ai agents with typed output and no
bound model. The reviewer returns notes only (`kind`, `quote`, `text`, `your_line`):
the schema has no field for replacement prose, so a review cannot rewrite the
author. The rewriter runs only when the author asks on one note, and its text is
stored as a suggestion until accepted, then marked `ai`. Notes anchor by text quote
(`services/anchors.py`) and provenance is remapped on every save
(`services/provenance.py`). `EDITOR_MODEL` picks an OpenRouter model, or `stub` for
tests; requests go only to zero-data-retention endpoints. Draft text, notes, rules,
samples and skills never reach logs; Detto exports no traces.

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
