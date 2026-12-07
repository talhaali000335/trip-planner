# AI Trip Planner

Multi-agent trip planner: **LangGraph** (supervisor + date / flight / weather / hotel / budget / itinerary agents), an **MCP** travel server, guardrails, a grounding (hallucination) check, and a human approval step.

| Part | Tech | Host |
|---|---|---|
| `frontend/` | React + Vite, 3 screens (Plan, Agent workspace, My trips) + login | **Vercel** |
| `backend/` | Django REST + JWT + LangGraph | Render / Railway / ECS (long-running) |
| `mcp_server/` | FastMCP (weather, flights, stays, best dates), bearer-token protected | Render / Railway |
| Postgres | users, trips, audit log, **LangGraph checkpoints** | Neon (free plan) |
| MongoDB | provider cache (TTL index) + finished itineraries | MongoDB Atlas |

> Vercel hosts only the React app. Agent runs are long and pause for human approval, which doesn't fit serverless time limits.

## Flow
`input guardrail → supervisor → date → flights → weather → stays → budget (pure Python) → itinerary (LLM) → grounding check → human review (interrupt) → output guardrail`

- Grounding check: flight/hotel IDs must exist in tool results, no money amounts in LLM text, correct day count. It retries twice, then escalates to the human.
- All money math is done in code. The LLM never computes prices.
- Approve / Edit (feedback loops back to the itinerary agent) / Reject.

## LLM (Groq free tier)
Get a free key at console.groq.com and set `GROQ_API_KEY`. Default model `llama-3.3-70b-versatile` (change with `LLM_MODEL` if Groq retires it). Free tier has rate limits, so a run can fail with a rate-limit error; just retry. Smaller open models sometimes produce invalid IDs, which is exactly what the grounding check catches and retries.

## Demo data
`TRAVEL_PROVIDER=mock` (default) returns **simulated** flights and stays so everything runs without paid keys (the UI shows a demo banner). Weather uses Open-Meteo (no key). To go live, add a provider in `mcp_server/providers.py` that returns the same schema, then call it in `server.py`.

## Run locally
```bash
cp .env.example .env            # fill GROQ_API_KEY, SECRET_KEY, MCP_AUTH_TOKEN
docker compose up --build       # postgres, mongo, mcp (:8001), backend (:8000)
cd frontend && cp .env.example .env.local && npm install && npm run dev   # :5173
```
Without Docker: start Postgres + Mongo yourself, then `pip install -r backend/requirements.txt -r mcp_server/requirements.txt`, run `python server.py` in `mcp_server/`, and `python manage.py migrate && python manage.py createcachetable && python manage.py runserver` in `backend/`.

Tests: `cd backend && pytest -q`.

## Deploy
1. **GitHub**: `git init && git add . && git commit -m "init" && git remote add origin <url> && git push -u origin main`. CI (`.github/workflows/ci.yml`) lints, tests and builds on every push.
2. **Neon Postgres**: create a free project at neon.com, copy the *direct* (non-pooled) connection string, and use it as `DATABASE_URL` on the backend.
2. **MongoDB Atlas**: create a cluster, add a DB user, allow your hosts' IPs, copy the URI.
3. **Render**: New → Blueprint → select the repo (`render.yaml` creates the backend and MCP free web services; Postgres comes from Neon). Fill the `sync: false` env vars: `MONGODB_URI`, `MCP_TRAVEL_URL` (`https://<mcp>.onrender.com/mcp`), `MCP_AUTH_TOKEN` (same value on both services), `GROQ_API_KEY`, `CORS_ALLOWED_ORIGINS`, and set `ALLOWED_HOSTS` to your backend hostname. Verify plan limits on Render first; free tiers sleep and free Postgres can expire.
4. **Vercel**: Import the repo, set **Root Directory = `frontend`**, add env `VITE_API_URL=https://<backend>.onrender.com/api`. Then put your Vercel URL into the backend's `CORS_ALLOWED_ORIGINS` (preview URLs need adding too).
5. Create an admin if you want one: `python manage.py createsuperuser` (set a non-default `ADMIN_URL`).

## Security notes
- JWT: 15-min access tokens, rotating refresh tokens; tokens live in `sessionStorage` (an XSS would expose them, so the CSP in `frontend/vercel.json` blocks third-party scripts; consider httpOnly cookies for a hardened version).
- Every trip query is scoped to the user; per-day trip cap, throttling (shared DB cache), strict input validation, CORS locked to your frontend.
- Tool output and user text are treated as data (length caps, injection filter); each service holds only its own secrets; the MCP server requires a bearer token.
- Audit log records events without PII. Never commit `.env`.

## Known limits
- Runs are started in a background thread of the backend process; if the process restarts mid-run, the trip shows as running until you retry (checkpoints survive, but auto-resume isn't implemented). For heavier use, move runs to a worker (Celery/RQ).
- Weather beyond ~15 days shows last year's same dates as a "typical" guide.
