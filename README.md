# AI Regression Testing Copilot

Production-oriented SaaS platform for autonomous website regression testing. Users provide a website URL plus optional credentials, exclusions, and priority pages. The platform crawls the site, plans tests with an LLM, executes browser and API checks with Playwright, and produces JSON, Excel, and PDF reports.

## Architecture

- `apps/web`: Next.js App Router dashboard written in TypeScript and Tailwind CSS.
- `services/api`: FastAPI service for authentication, test run management, persistence, reporting metadata, and Jira dispatch.
- `services/worker`: Python worker containing the autonomous crawler, test planner, Playwright executor, AI bug analysis, and report generation.
- `infra/postgres`: SQL bootstrap schema.
- `.github/workflows`: CI pipeline for linting, tests, and container builds.

## Quick Start

1. Copy `.env.example` to `.env`.
2. Set `OPENAI_API_KEY`, optional `GEMINI_API_KEY`, and optional Jira credentials.
3. Run `docker compose up --build`.
4. Open `http://localhost:3000`.
5. Submit `https://zernyxhub.com` or any target website.

If you run the services manually instead of Docker, start PostgreSQL first and set:

```powershell
$env:DATABASE_URL="postgresql+asyncpg://copilot:copilot@127.0.0.1:5432/copilot"
$env:SYNC_DATABASE_URL="postgresql://copilot:copilot@127.0.0.1:5432/copilot"
$env:JWT_SECRET="dev-secret"
$env:NEXT_PUBLIC_API_URL="http://127.0.0.1:8000"
```

Then run the API on port `8000` before clicking Sign In.

Generated reports and screenshots are written to:

```text
artifacts/<test-run-id>/reports/regression-report.pdf
artifacts/<test-run-id>/reports/regression-report.xlsx
artifacts/<test-run-id>/reports/regression-report.json
artifacts/<test-run-id>/screenshots/
```

## Generic Website Support

No domain-specific logic is hardcoded. ZernyxHub is only a demonstration target. Credentials, authentication URL, excluded paths, and priority pages are supplied per test run and stored as encrypted run configuration in production deployments.

## Core Capabilities

- Autonomous crawl and site map generation
- Guest and authenticated exploration
- Dynamic form, link, button, image, table, menu, dashboard, search, and filter discovery
- Functional testing for navigation, redirects, forms, and broken components
- Console and network monitoring
- API health collection from browser network traffic
- Visual screenshot baselines and comparison hooks
- LLM-generated test plans and QA bug reports
- JSON, Excel, and PDF reporting
- Jira ticket creation with logs and screenshots
