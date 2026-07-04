# AI-Powered GitHub Repository Recommender

A full-stack app that recommends GitHub repositories for a project idea using
real semantic search (sentence-transformers embeddings + cosine similarity),
a computed 0–100 repository health score, and short AI-generated "why this
matches" explanations (via Groq's free API, with a deterministic template
fallback so the app works with zero keys besides GitHub).

- **Frontend:** React + Vite + Tailwind CSS, styled to match GitHub's real
  Primer design language, with a manual light/dark theme toggle.
- **Backend:** FastAPI (async), GitHub REST Search API, sentence-transformers
  (`all-MiniLM-L6-v2`), Groq API (`llama-3.3-70b-versatile`), optional
  Postgres as a cache/analytics layer only.

---

## 1. Prerequisites

- Python 3.10+
- Node.js 18+
- (Optional) PostgreSQL — the app runs fine without it
- (Optional) A GitHub personal access token — raises your rate limit from
  60 req/hr to 5000 req/hr, but the app works without one
- (Optional) A **free** Groq API key — without it, explanations use a
  deterministic template instead of an LLM

### Get a free Groq API key (optional but recommended)

1. Go to https://console.groq.com/keys
2. Sign up / log in (free tier, no credit card required)
3. Click "Create API Key", copy it
4. Paste it into `backend/.env` as `GROQ_API_KEY=...`

### Get a GitHub token (optional)

1. Go to https://github.com/settings/tokens
2. Generate a classic token with no special scopes (public repo search only
   needs a token to raise the rate limit — `public_repo` scope is enough if
   you want to be explicit)
3. Paste it into `backend/.env` as `GITHUB_TOKEN=...`

---

## 2. Backend setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# edit .env and add GROQ_API_KEY / GITHUB_TOKEN / DATABASE_URL if you have them

uvicorn app.main:app --reload --port 8000
```

The API is now running at http://localhost:8000. Interactive docs at
http://localhost:8000/docs.

**Note on Postgres:** `DATABASE_URL` is entirely optional. If it's unset or
the database is unreachable, the app logs a warning at startup and continues
to serve search requests normally — Postgres is only used to cache repo
metadata and log search analytics, never for the core search pipeline.

---

## 3. Frontend setup

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

The app is now running at http://localhost:5173 and proxies `/api/*`
requests to the backend at `http://localhost:8000` (see `vite.config.js`).

---

## 4. Using the app

1. Pick a project domain from the tabs (AI, Web Development, Cybersecurity, etc.)
2. Type a free-text description of what you want to build
3. Click "Find repos" — the backend fetches candidates from GitHub, ranks
   them by semantic similarity to your description, scores their health,
   and generates a short match explanation for each
4. Use the left sidebar to filter by language, star range, license, or
   last-updated window, and to change the sort order — this re-runs against
   the already-fetched candidate set (GitHub responses are cached, so
   filtering doesn't re-hit the GitHub API)

---

## 5. Project structure

```
backend/app/
  main.py                      # app factory, CORS, lifespan DB init
  core/config.py                # pydantic-settings env config
  core/database.py              # async SQLAlchemy engine/session, graceful fallback
  models/repository.py          # CachedRepository + SearchQueryLog ORM models
  schemas/search.py             # Pydantic DTOs
  services/github_service.py    # domain->topic map, query builder, retries, caching
  services/embedding_service.py # sentence-transformers embeddings + cosine ranking
  services/health_service.py    # 0-100 health scoring
  services/groq_service.py      # Groq explanation generator + template fallback
  services/search_service.py    # orchestrates fetch -> rank -> filter -> sort
  routers/search.py, domains.py, meta.py
  utils/cache.py                # shared TTL caches

frontend/src/
  api/client.js
  components/                   # DomainSelector, SearchBar, FilterPanel, RepoCard, ...
  context/ThemeContext.jsx      # light/dark theme (React state, OS-preference default)
  hooks/useDebounce.js
  pages/Home.jsx
  App.jsx, main.jsx, index.css
```

---

## 6. Production notes

- All service boundaries pass typed Pydantic models — no bare dicts.
- GitHub, Groq, and Postgres calls are all wrapped in retry/fallback logic;
  a failure in any one of them degrades gracefully instead of crashing search.
- GitHub responses and embeddings are cached in-process (TTL cache) to
  respect GitHub's rate limits and avoid recomputing embeddings.
- CORS origins are controlled via the `CORS_ORIGINS` env var.
- Theme persistence uses React state only (not `localStorage`), per the
  requirement that this also be safely embeddable as a Claude.ai artifact.
  If deploying as a standalone app, swapping `ThemeContext.jsx` to persist
  to `localStorage` is a small, isolated change.
