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

## Drafts and the editor

A draft's `spans` say where each character came from: `typed`, `said` (copied from
the author's notes) or `ai` (editor text the author accepted). The server owns them:
a save can only add typed text. Every change raises `revision`; a write against an
older revision answers 409. The editor never changes a draft: a review returns
notes, and only accepting a note puts text in.

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/api/drafts` | Drafts, most recently edited first |
| POST | `/api/drafts` | `{title, idea_id?, capture_ids?}`: blank, or started from an idea's notes as said text |
| GET | `/api/drafts/{id}` | Body, spans, revision and open notes (`start`/`end` null once the quoted text is gone) |
| PUT | `/api/drafts/{id}` | Save `{title, body_md, revision}` |
| DELETE | `/api/drafts/{id}` | Delete a draft |
| POST | `/api/drafts/{id}/review` | Run the editor `{revision, skill_id?}`; replaces the open notes; 503 when the editor is off |
| POST | `/api/drafts/{id}/notes/{note}/rewrite` | Ask for a rewrite of the note's sentence; stored as a suggestion only |
| DELETE | `/api/drafts/{id}/notes/{note}/rewrite` | Discard the suggestion |
| POST | `/api/drafts/{id}/notes/{note}/accept` | Put the suggestion (as `ai`) or the author's own line (as `said`) into the draft |
| POST | `/api/drafts/{id}/notes/{note}/dismiss` | Close a note |
| GET | `/api/editor` | Guide, rules (the two locked rules first, `id` null), samples, skills, and whether the editor is available |
| PUT | `/api/editor/instructions` | The author's guide (their AGENTS.md for the editor) |
| POST, PATCH, DELETE | `/api/editor/rules[/{id}]` | Add, edit or switch off, remove a rule |
| POST, DELETE | `/api/editor/samples[/{id}]` | Add or remove a writing sample |
| POST, PUT, DELETE | `/api/editor/skills[/{id}]` | Add, edit or remove a skill |
