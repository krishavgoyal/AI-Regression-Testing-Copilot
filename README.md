# AI Regression Testing Copilot

A tool I built to automate the boring parts of QA. You give it a website URL, it crawls every page, runs tests using Playwright, and hands you back a professional PDF report — no manual test scripts needed.

The idea came from watching QA cycles slow down releases. Instead of writing test cases by hand, I wanted something that could figure out what to test on its own using an LLM, execute those tests in a real browser, and produce something a non-technical stakeholder could actually read.

## What it does

- Crawls your website and builds a site map automatically
- Logs in with credentials you provide (for authenticated pages)
- Plans and runs functional tests on forms, navigation, buttons, and dynamic content
- Captures full-page screenshots of every page it visits
- Uses AI to analyze what it finds and write up bug reports with severity ratings and fix suggestions
- Generates a PDF report ready to share with your team or client

## Tech stack

- **Frontend:** Next.js 16 (App Router), TypeScript, Tailwind CSS
- **API:** FastAPI + PostgreSQL + Redis
- **Testing engine:** Playwright + Python, LLM-powered test planner (OpenAI / Gemini)
- **Reports:** ReportLab PDF generation
- **Infrastructure:** Docker Compose (fully containerized)

## Project structure

```
apps/web/          → Next.js dashboard
services/api/      → FastAPI REST API + auth
services/worker/   → Crawler, test executor, report generator
infra/postgres/    → DB schema
```

## Running locally

1. Copy the example env file and fill in your keys:
   ```bash
   cp .env.example .env
   ```
2. Set at minimum: `OPENAI_API_KEY` (or `GEMINI_API_KEY`)
3. Start everything:
   ```bash
   docker compose up --build
   ```
4. Open `http://localhost:3000`, create an account, and submit any website URL.

Reports and screenshots are saved to `artifacts/<run-id>/`.

## Environment variables

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | Yes | PostgreSQL connection string (`postgresql+asyncpg://...`) |
| `SYNC_DATABASE_URL` | Yes | Same DB, sync driver (`postgresql+psycopg://...`) |
| `REDIS_URL` | Yes | Redis connection string |
| `JWT_SECRET` | Yes | Random secret for signing tokens |
| `OPENAI_API_KEY` | Yes* | Powers the test planner and bug analyzer |
| `GEMINI_API_KEY` | No | Alternative to OpenAI |
| `CORS_ORIGINS` | No | Comma-separated list of allowed frontend origins (default: `http://localhost:3000`) |
| `NEXT_PUBLIC_API_URL` | Build arg | URL the browser uses to reach the API (default: `http://localhost:8000`) |

*One of OpenAI or Gemini is required.
