# Architecture

A job-application tracker: a Kanban board, a saved CV, and AI help (fit analysis, CV tailoring) powered by Groq.

```mermaid
flowchart LR
    B[Browser<br/>React SPA] -->|"/api/* (same origin)"| S[Render static site<br/>rewrite rule]
    S -->|strip /api| A[FastAPI API<br/>Render web service]
    A -->|SQLModel / SQLAlchemy| D[(Supabase Postgres<br/>Session pooler)]
    A -->|JSON-schema chat call| G[Groq API<br/>gpt-oss-20b]
    M[migrate.py<br/>Alembic] -.runs before start.-> D
```

## Request flow

1. The browser only ever talks to its own origin. `/api/*` is forwarded to the API by Render's rewrite rule (Vite's dev proxy locally, nginx in Docker). Because it is same-origin, the session cookie needs no CORS credentials ([ADR 0002](adr/0002-cookie-sessions-via-same-origin-proxy.md)).
2. FastAPI authenticates the request (cookie or `Authorization: Bearer`), applies rate limits, and runs the route.
3. Routes are thin: `routers/*` handle HTTP, `services/*` hold queries and rules, `ai_service.py` is the only code that talks to Groq.
4. Every request gets an ID (`X-Request-ID`), logged as JSON and shown in 500 responses so a user report can be traced.

## Backend layout (`backend/`)

| Path | Responsibility |
|---|---|
| `main.py` | App assembly: middleware, CORS allowlist, routers, `/health` (checks the DB) |
| `routers/` | `auth`, `applications`, `cv`, `ai` |
| `services/` | Query and business rules shared by routers |
| `models.py`, `schemas.py` | Tables (SQLModel) vs. request/response shapes (Pydantic) |
| `ai_service.py` | Groq calls: strict JSON schema, validation, timeout and retry, prompt-injection fencing |
| `auth_utils.py`, `dependencies.py` | Argon2id hashing, JWT with a per-user `token_version`, cookie + CSRF header check |
| `rate_limit.py`, `observability.py` | slowapi limits; JSON logging and request IDs |
| `migrations/`, `migrate.py` | Alembic revisions; `migrate.py` stamps a pre-Alembic DB then upgrades ([ADR 0003](adr/0003-alembic-migrations-on-deploy.md)) |

## Data model

- `User` (email, Argon2id hash, `token_version`)
- `Application` (company, role, status, job description, dates; `analysis` JSON + `analyzed_at` stored after an AI fit check, cleared when the description changes)
- `BaseCV` (one per user; education, skills, experience, projects as JSON columns)

## Security decisions

- Session token is an httpOnly, Secure, SameSite=Lax cookie; cookie-authenticated writes also need `X-Requested-With`. Logout bumps `token_version`, revoking every earlier token.
- CORS is an exact allowlist; no wildcard origins.
- Login, registration and AI endpoints are rate limited (AI per account, because it spends real quota).
- CV and job-description text is fenced in tags and treated as data by the AI prompt.
- Known limit: rate-limit counters are in process memory (one API instance). Set `RATE_LIMIT_STORAGE_URI` to Redis before scaling out.

## Deployment

Render hosts two services (`render.yaml`): the static frontend and the API. The API start command runs `python migrate.py` first, so a failing migration fails the deploy and the previous version keeps serving. The database is Supabase Postgres ([ADR 0001](adr/0001-move-database-to-supabase.md)). The free tiers sleep when idle, so the first request after a pause can take about a minute.

## Testing

- Backend: pytest against in-memory SQLite with a mocked Groq client, plus migration tests that run Alembic on real files.
- Frontend: Vitest + React Testing Library unit tests, and Playwright journeys (demo, register/add/edit/undo-delete, 404) against a real API in CI.
