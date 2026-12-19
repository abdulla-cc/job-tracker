# Job Application Tracker

[![CI](https://github.com/abdulla-cc/job-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/abdulla-cc/job-tracker/actions/workflows/ci.yml)
![backend coverage](https://raw.githubusercontent.com/abdulla-cc/job-tracker/badges/backend-coverage.svg)
![frontend coverage](https://raw.githubusercontent.com/abdulla-cc/job-tracker/badges/frontend-coverage.svg)

A full-stack, AI-powered app for tracking job applications and tailoring CVs. Built while job-hunting as a final-year CS (AI) student. 

**Try it without signing up:** open the live app and click **Try the demo**. You get a throwaway account pre-filled with sample applications (deleted after a day; AI features are off in demo mode to protect the free API quota).

**Design docs:** [Architecture](docs/ARCHITECTURE.md) · [Decision records](docs/adr) · [Postmortem: database expiry](docs/postmortems/2026-12-database-expiry.md)

## 🔗 Live Links

- **🌐 Live Web App**: [https://job-tracker-web-ckxo.onrender.com](https://job-tracker-web-ckxo.onrender.com) (free hosting: the first request after idle can take up to a minute)
- **⚡ Interactive API Docs**: [https://job-tracker-api-ea85.onrender.com/docs](https://job-tracker-api-ea85.onrender.com/docs)
- **🩺 API Health Check**: [https://job-tracker-api-ea85.onrender.com/health](https://job-tracker-api-ea85.onrender.com/health)

## 🌟 Key Features

- **Interactive Kanban Board**: Track applications visually from "Applied" to "Offer". Features animated status borders and an empty-state hero dashboard.
- **AI Job Description Matcher**: Paste a job posting and use an LLM on **Groq** (GPT-OSS 20B by default) to instantly extract requirements, generate a CV fit score, and get actionable tailoring tips.
- **Modern Warm Aesthetic**: A highly polished UI using a custom beige/brown color palette (`#f5f0eb`, `#8B5E3C`), limelight navigation, animated background grids, and holographic login walls.
- **Secure Authentication**: Built-in registration and login using JWT and Argon2 password hashing.
- **Production-Ready Dockerization**: Multi-stage Nginx container for the frontend with client-side SPA routing, Uvicorn backend with persistent SQLite volume storage, and Render Blueprint Infrastructure as Code.

## 🛠 Stack

| Layer | Choice | Why |
|---|---|---|
| **API** | FastAPI | Type-driven validation, auto-generated OpenAPI docs |
| **ORM** | SQLModel | Models and API schemas in one type system; Postgres-ready |
| **DB** | SQLite / PostgreSQL (Supabase) | Zero-config SQLite for dev/Docker; PostgreSQL in production |
| **Auth** | JWT + Argon2 | Stateless API, memory-hard password hashing |
| **AI** | Groq (GPT-OSS 20B, configurable via `GROQ_MODEL`) | Fast inference for job-description analysis |
| **Frontend** | React 19 + Vite | Fast, modern component rendering |
| **Styling** | Tailwind CSS v4 + shadcn/ui | Utility-first styling with accessible, animated components (Framer Motion) |
| **Container** | Docker & Compose | Multi-stage Nginx build + persistent volume storage |
| **Deployment** | Render (Blueprint) | Automated CI/CD with `render.yaml` |

## 🚀 Running Locally

### Option A: Running with Docker Compose (Recommended)

Make sure Docker Desktop is installed and running, then:

```bash
# 1. Create your environment file from template
cp .env.example .env
# Edit .env to add your GROQ_API_KEY and a JWT_SECRET

# 2. Build and start both containers
docker compose up --build
```
- **Frontend App**: `http://localhost:3000`
- **Backend API**: `http://localhost:8000`
- **API Docs**: `http://localhost:8000/docs`
- *Your SQLite database is safely persisted in the `backend_data` Docker volume.*

---

### Option B: Running Bare-Metal (Two Terminals)

#### 1. Backend (FastAPI)

```bash
cd backend
python -m venv venv
source venv/Scripts/activate      # Git Bash on Windows; macOS/Linux: source venv/bin/activate
pip install -r requirements-dev.txt   # app + test dependencies
python migrate.py                     # create/upgrade the database schema
uvicorn main:app --reload
```
*API runs at `http://127.0.0.1:8000`. Interactive docs at `/docs`.*

#### 2. Frontend (React / Vite)

```bash
cd frontend
npm install
npm run dev
```
*App runs at `http://localhost:5173`.*

The app calls the API at `/api/*` on its own address; the dev server (and `vite preview`) forward that to `http://localhost:8000`. Set `API_PROXY_TARGET` to point at another backend. In production the same `/api/*` forwarding is done by Render's rewrite rule (see `render.yaml`) or, under Docker, by nginx.

## ☁️ Deployment (Render)

This repository includes a [`render.yaml`](render.yaml) Blueprint that configures the entire stack in one click:
1. Push your repository to GitHub.
2. In the [Render Dashboard](https://dashboard.render.com/), click **New** &rarr; **Blueprint**.
3. Connect your repository. Render will automatically configure:
   - The FastAPI web service with auto-generated JWT secrets.
   - The React static site with SPA routing and automatic API URL injection.
4. In the backend's environment variables, set:
   - `GROQ_API_KEY`: your Groq API key.
   - `DATABASE_URL`: a PostgreSQL connection string. Production uses [Supabase](https://supabase.com) (Session pooler URI, which works over IPv4). Special characters in the password must be URL-encoded, e.g. `@` → `%40`.

> Render's free PostgreSQL databases expire after 30 days, so the database is hosted on Supabase instead. Supabase pauses free projects after a period of inactivity; resume them from the Supabase dashboard.

## 🧪 Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest -v
```

The suite covers CRUD, input validation, authentication, per-user data isolation and the AI service (with the Groq client mocked), using an in-memory SQLite database via FastAPI's dependency overrides. Tests never touch your development database, and CI runs them on every push.

## 🏗 Design Notes

- **API schemas are separate from DB models** (`schemas.py` vs `models.py`) so clients cannot set server-controlled fields such as `id`, `created_at`, or `user_id`.
- **UI Components** utilize `framer-motion` for complex animations like the moving border beams, which react dynamically to application statuses (e.g., green for 'Offer', warm brown for 'Interviewing').
- **Multi-stage Docker builds** compile React assets in a Node environment, then transfer the lightweight static files to an alpine Nginx web server (~25MB) with SPA fallback routing.
- **Passwords are hashed with Argon2id**, never stored or logged in plaintext.
- **Sessions**: login sets an `httpOnly`, `Secure`, `SameSite=Lax` cookie, so page scripts can never read the token (an XSS bug can't steal it). Data-changing requests authenticated by that cookie must also send `X-Requested-With`, which a form on another site cannot add (CSRF defence). Tokens carry a version; **logout bumps it, revoking every token issued before** (`POST /auth/logout`). API clients and Swagger `/docs` can still use `Authorization: Bearer`. `JWT_SECRET` must be at least 32 characters or the API refuses to start; set `COOKIE_SECURE=false` only for plain-http local development.
- **CORS is an exact allowlist**: only the origins in `CORS_ORIGINS` (set to the frontend's full `https://…onrender.com` address in production) can call the API from a browser; there are no wildcards. Locally it defaults to the Vite and Docker dev ports.
- **Rate limits** (slowapi): login 10/min and registration 10/hour per IP address; the AI endpoints 10/min and 100/day per account, because each call spends Groq quota. Over the limit returns 429 with `Retry-After`. Counters are in memory, which suits the single Render instance; they reset on restart, and a multi-instance setup would point `RATE_LIMIT_STORAGE_URI` at Redis.
- **Schema changes go through Alembic migrations** (`backend/migrations/`). `migrate.py` runs before the API starts on every deploy; if a migration fails, the new version never starts. Databases created before Alembic are stamped at the baseline revision, so existing data is untouched. To add a change: edit `models.py`, then `alembic revision --autogenerate -m "describe it"`, review the file, and commit it.

## 🗺 Roadmap

- [x] Phase 1 — Data layer, CRUD, tests
- [x] Phase 2 — Auth (registration, login, JWT, per-user scoping)
- [x] Phase 3 — AI job-description analysis (Groq integration)
- [x] Phase 4 — React frontend (Tailwind v4, Kanban board, AI cards)
- [x] Phase 5 — Docker + deployment (Multi-stage Dockerfiles, Compose, Render Blueprint)

## Testing

| Layer | Tool | Command |
|---|---|---|
| Backend (API, AI service with mocked Groq, migrations) | pytest + pytest-cov | `cd backend && pytest --cov` |
| Frontend units/components | Vitest + React Testing Library | `cd frontend && npm run test:coverage` |
| End-to-end (real browser, real API) | Playwright | `cd frontend && npm run build && npm run e2e` (needs the API on :8000 and `npm run preview` on :4173) |

CI runs all three on every push. The coverage badges are regenerated on `main` by the `badges` job and read from the `badges` branch. Frontend coverage counts only what the Vitest unit tests execute; the pages are exercised by the Playwright tests, which are not included in that number.
