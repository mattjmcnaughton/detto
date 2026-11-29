# Frontend

The React frontend (Vite, TanStack Router and Query, zustand, Tailwind), scaffolded from the
[frontend-react](https://github.com/mattjmcnaughton/templates) Copier template.

## Setup

```sh
pnpm install
```

## Development

The frontend dev server runs independently and proxies `/api` to the backend on port 8000:

```sh
# Start backend
just dev-be

# Start frontend (in a separate terminal)
just dev-fe

# Or start both
just dev
```

## Production

Build the frontend for production:

```sh
cd src/detto/web/frontend && pnpm run build
```

The built files in `dist/` are served by FastAPI via `web/serve.py`.
