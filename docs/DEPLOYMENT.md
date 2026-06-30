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

## Environment Variables

Required:

- `DATABASE_URL`
- `SYNC_DATABASE_URL`
- `JWT_SECRET`

Optional:

- `OPENAI_API_KEY`
- `GEMINI_API_KEY`
- `JIRA_BASE_URL`
- `JIRA_EMAIL`
- `JIRA_API_TOKEN`
- `JIRA_PROJECT_KEY`
