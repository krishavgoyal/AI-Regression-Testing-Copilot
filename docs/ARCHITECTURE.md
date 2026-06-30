# Architecture

## Runtime Services

1. Next.js dashboard accepts test run input, shows active status, and renders results.
2. FastAPI stores users, test runs, discovered site maps, bugs, screenshots, and report metadata.
3. Redis queues run IDs for asynchronous execution.
4. Python worker crawls target websites, authenticates when credentials are supplied, executes Playwright checks, calls AI analyzers, writes reports, and persists results.
5. PostgreSQL is the system of record.

## Website-Agnostic Testing Flow

1. User submits target URL and optional auth details.
2. Backend creates a queued `test_runs` record.
3. Worker discovers reachable same-host pages using Requests and BeautifulSoup.
4. AI planner creates a dynamic plan from discovered structure.
5. Playwright opens pages, optionally authenticates, captures screenshots, observes console and network traffic, inspects forms/buttons/links/images/tables/navigation, and records findings.
6. AI bug analyzer upgrades raw findings into QA-style reports.
7. Report generator writes JSON, Excel, and PDF artifacts.
8. Jira client creates tickets when Jira credentials are configured.

## Security Notes

- Credentials are supplied per run and are never hardcoded.
- Production deployments should encrypt `auth_config` with a KMS-backed application key.
- Browser workers should run in isolated containers with egress allowlists for enterprise tenants.
- Add tenant IDs to all tables before multi-tenant billing rollout.
