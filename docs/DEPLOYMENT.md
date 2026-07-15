# Deployment Guide

## Local

```bash
cp .env.example .env
docker compose up --build
```

Dashboard: `http://localhost:3000`

API docs: `http://localhost:8000/docs`

## Production

1. Build and push the three images: `web`, `api`, and `worker`.
2. Provision managed PostgreSQL and Redis.
3. Store API keys and Jira credentials in a secret manager.
4. Run multiple worker replicas for parallel scans.
5. Mount durable object storage for `/app/artifacts` or replace local report paths with S3/GCS URLs.
6. Place API and web behind HTTPS with WAF and tenant-aware rate limits.

## Railway

Railway deployment can use two services:

1. API service
   - Source: this repository
   - Root directory: leave empty so Railway builds from the repository root
   - Dockerfile path: `services/api/Dockerfile`
   - Start command: leave empty because the Dockerfile uses Railway's `PORT`
   - Required variables:
     - `DATABASE_URL`: Railway Postgres URL
     - `SYNC_DATABASE_URL`: optional if `DATABASE_URL` is set; the worker can derive the sync URL
     - `REDIS_URL`: Railway Redis URL. Use `rediss://...` when your Redis provider requires TLS.
     - `JWT_SECRET`: a long random string
     - `RUN_WORKER_IN_API=true`
     - `CORS_ORIGINS=https://your-vercel-or-railway-web-url`
     - `MAX_PAGES=20` for small demo deployments, increase on paid resources
     - `MAX_DEPTH=3` for small demo deployments, increase on paid resources

2. Web service
   - Source: this repository
   - Root directory: `apps/web`
   - Dockerfile path: `apps/web/Dockerfile`
   - Required variables:
     - `NEXT_PUBLIC_API_URL=https://your-railway-api-url`

The API image includes the Playwright worker and starts it inside the API process when
`RUN_WORKER_IN_API=true`. This is the simplest Railway setup because API downloads,
queue consumption, screenshots, and PDF generation all live in one deployable service.

Reports and screenshots are still written to `/app/artifacts` locally, but they are also
stored in PostgreSQL. That fallback prevents `Report file not found` when Railway
restarts a container or when API and worker filesystems are not shared.

## Environment Variables

Required:

- `DATABASE_URL`
- `JWT_SECRET`

Recommended for production:

- `SYNC_DATABASE_URL`
- `REDIS_URL`
- `RUN_WORKER_IN_API`
- `CORS_ORIGINS`

Optional:

- `OPENAI_API_KEY`
- `GEMINI_API_KEY`
- `JIRA_BASE_URL`
- `JIRA_EMAIL`
- `JIRA_API_TOKEN`
- `JIRA_PROJECT_KEY`
