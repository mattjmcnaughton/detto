# Running and debugging Detto on an Amp Box

Detto runs as the `detto` deployment on the shared Amp Box `mattjmcnaughton/apps`,
with Neon PostgreSQL and Auth0 sign-in, the way accanto does (accanto's
`docs/technical/box-operations.md` is the longer original). Detto holds private
writing: debug from logs, health endpoints, schema state and provider metadata, and
never read ideas or notes.

## What runs where

| Piece | Where | Notes |
| --- | --- | --- |
| Build | The orb running `amp boxes deploy` | `scripts/box-build.sh` builds a relocatable CPython 3.12, the locked dependencies and the detto wheel with the SPA into `box-release/`. No source, tests or fixtures ship. |
| Web service | Box `mattjmcnaughton/apps`, deployment `detto`, service `web` | Defined in `.amp/box.yaml`. Uvicorn access logs are off. |
| Deploy target | `.amp/box-deploy.json` | Custom domain `detto.mattjmcnaughton.com`; `*.mattjmcnaughton.com` already points at Amp, so no DNS change is needed. |
| Database | Neon project `detto` (`withered-fog-22812388`, aws-us-east-1, Postgres 17) | `detto_owner` runs migrations and never reaches the Box. `detto_app` is the restricted runtime login in the Box's `DATABASE_URL`. |
| Sign-in | Auth0 tenant `dev-evqkptxpc4td3ce4`, application for Detto | Callback `https://detto.mattjmcnaughton.com/api/auth/callback`. |

## Configuration

On the deployment, never in Git. Set with `manage_amp` (topics `secrets` and
`environment_variables`, scope `box`, box `mattjmcnaughton/apps`, deployment `detto`);
changes take effect on the next deploy.

- Secrets: `DATABASE_URL` (the `detto_app` asyncpg URL with `?ssl=verify-full`),
  `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`, `OIDC_ALLOWED_EMAILS` (a JSON list, such as
  `["me@example.com"]`), `BROWSER_CSRF_SECRET` (32+ random characters).
- Editor: secret `OPENROUTER_API_KEY` and environment variable `EDITOR_MODEL`
  (an OpenRouter model id, such as `anthropic/claude-sonnet-5.5`). Unset, the
  editor answers 503 and the app otherwise works. `stub` is refused on the public
  origin.
- Environment variable: `OIDC_ISSUER`, exactly as the discovery document reports it,
  with the trailing `/`.
- Set by Amp: `PORT` and `AMP_DEPLOYMENT_URL`, which becomes `BROWSER_ORIGIN`. A
  public HTTPS origin also turns off `/docs` and `/openapi.json`.

To let another person in, add their email to `OIDC_ALLOWED_EMAILS` and redeploy.
Their first sign-in creates their User; they see only their own ideas.

## Deploying

Deploys use pushed code only:

```sh
amp boxes deploy
```

Check `"status": "ready"` and `deployedCommitSHA`, then
`curl -s https://detto.mattjmcnaughton.com/readyz`.

Migrate **before** deploying code that needs a new schema, from an orb, with the
owner credential:

```sh
PGSSLROOTCERT=/etc/ssl/certs/ca-certificates.crt \
DATABASE_URL="<detto_owner asyncpg URL with ?ssl=verify-full>" \
uv run alembic upgrade head
```

Then grant the runtime login the new tables (rerun the whole recipe):

```sql
GRANT USAGE ON SCHEMA public TO detto_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO detto_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO detto_app;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
```

`/readyz` returns 503 `schema incompatible` until the database is at
`SCHEMA_REVISION` in `src/detto/routers/health.py`.

## Debugging

```sh
amp boxes deployments mattjmcnaughton/apps          # status, ID, port, commit
amp boxes exec mattjmcnaughton/apps --deployment detto \
  'curl -s localhost:<port>/healthz; echo; curl -s localhost:<port>/readyz'
amp boxes exec mattjmcnaughton/apps \
  'sudo journalctl -u amp-box-deploy-<deployment-id>-svc-web.service -n 200 --no-pager -o cat'
```

- `/readyz` `"database": "unreachable"`: check `DATABASE_URL`, Neon status and TLS.
- `/readyz` `"schema incompatible"`: run the migration.
- `/api/auth/login` answering 503: the issuer, origin, client ID or CSRF secret is
  missing or invalid.
- A person sent back to `/?refused=1`: their email is not verified or not in
  `OIDC_ALLOWED_EMAILS`.

Settings validation errors can echo configuration values, including emails and
connection URLs. Redact logs before pasting them anywhere.

## Privacy rules for agents

- Do not start Amp threads on the Box against the `detto` deployment and do not
  enable the Box review widget on it: both can read live data.
- Keep the owner credential out of the checkout and out of transcripts.
