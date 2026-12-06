# API Reference

## Health

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/healthz` | Liveness probe — returns 200 if the process is alive |
| GET | `/readyz` | Readiness probe: 200 when the database answers and is at the pinned schema revision, else 503 |

## Sign-in

Browser sign-in uses OIDC (Auth0) with PKCE, after accanto. Only a verified email in
`OIDC_ALLOWED_EMAILS` is admitted. Each (issuer, subject) is its own User; an email
never links two identities. The session cookie (`detto_session`) is HttpOnly and
Secure; the database stores only its SHA-256 digest.

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/api/auth/login` | Redirect to the provider; 503 until sign-in is configured |
| GET | `/api/auth/callback` | Finish sign-in; a refused identity lands on `/?refused=1` |
| GET | `/api/auth/session` | The signed-in email and the CSRF token for writes |
| POST | `/api/auth/logout` | End this session |

Every write needs `Origin` equal to `BROWSER_ORIGIN` and `X-CSRF-Token` from
`/api/auth/session`.

## Ideas and captures

Every route needs a session and only sees the signed-in User's records; another
User's idea answers 404. A capture's `body_md` is stored exactly as written.

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/api/ideas` | Ideas, most recently touched first, with note counts and `unfiled_count` |
| POST | `/api/ideas` | Create an idea: `{title}` |
| GET | `/api/ideas/{id}` | One idea with its captures, newest first |
| GET | `/api/captures/unfiled` | Captures not filed under any idea |
| POST | `/api/captures` | Save a note: `{body_md, idea_id?}` or `{body_md, new_idea_title?}`; neither leaves it unfiled |
| PATCH | `/api/captures/{id}` | File a capture: `{idea_id}`, `{new_idea_title}`, or `{}` to unfile it |
