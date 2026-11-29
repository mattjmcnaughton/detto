# detto

A writing companion: capture ideas, draft, edit, and publish in your own voice.

Detto ("said" in Italian) is for public writing: long-form posts for a Markdown
blog and short posts for X, Bluesky, and similar sites. Ideas grow over time by
voice and text, an editing agent comments on a draft without rewriting it, and
anything the agent does write stays marked as AI text. Read the
[product brief](docs/product/brief.md) and open the
[prototypes](docs/product/prototypes/).

## Getting Started

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- [just](https://just.systems/)
- [Docker](https://www.docker.com/) (for dependencies)
- [Node.js](https://nodejs.org/) 20+ and [pnpm](https://pnpm.io/) (for frontend)

### Installation

```sh
# Backend
uv sync --dev
cp .env.example .env

# Frontend
cd src/detto/web/frontend && pnpm install
```

### Database

```sh
# Start Postgres
docker compose up -d

# Run migrations
uv run alembic upgrade head
```

### Running

```sh
# Start both backend and frontend dev servers
just dev

# Or start separately
just dev-be   # Backend only
just dev-fe   # Frontend only
```

The API will be available at `http://localhost:8000`. The frontend dev server runs on its own port with API proxying.

## Development

```sh
# Check formatting and linting (backend + frontend)
just fmt
just lint

# Fix formatting and linting
just fmt-fix
just lint-fix

# Run type checker
just typecheck

# Backend-only or frontend-only variants
just fmt-be
just lint-fe
```

## Testing

```sh
# Run unit tests (backend + frontend)
just test-unit

# Run all tests
just test-all

# Full pre-push check
just gate
```

## Deployment

```sh
# Build Docker image
docker build -t detto .

# Run container
docker run -p 8000:8000 detto
```

## Frontend

The frontend lives in `src/detto/web/frontend/`. See `src/detto/web/frontend/README.md` for details.

## Architecture

See [docs/architecture.md](docs/architecture.md) for project structure and design decisions.

## API

See [docs/api.md](docs/api.md) for endpoint reference.

## License

[MIT](LICENSE)
