# API Design

## Auth

- `POST /auth/register`
- `POST /auth/login`

Both return `{ "access_token": "...", "token_type": "bearer" }`.

## Test Runs

`POST /test-runs`

```json
{
  "target_url": "https://zernyxhub.com",
  "auth_config": {
    "test_email": "email@example.com",
    "test_username": null,
    "test_password": "password123",
    "otp_placeholder": null,
    "authentication_url": null
  },
  "exclusions": ["/logout", "/billing/delete"],
  "priority_pages": ["https://zernyxhub.com/login"]
}
```

`GET /test-runs` returns recent runs.

`GET /test-runs/{run_id}` returns one run.

`GET /test-runs/{run_id}/bugs` returns AI-generated QA bug reports.

`GET /test-runs/{run_id}/reports` returns generated artifact paths.
