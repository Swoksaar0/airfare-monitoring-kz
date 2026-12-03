# Collection and alert safety (Issue #22)

## Operator access

`POST /api/v1/collect` requires a nonempty configured `COLLECT_API_KEY` and either
`X-Collect-Token` or `Authorization: Bearer ...`. The former takes precedence
when supplied and nonempty. Incorrect or missing credentials on an otherwise
valid request return 401 before collector dispatch. Invalid query parameters
return 422. Read-only route/history/analytics and collection-run summaries retain
their existing public contract. This is operator authentication, not per-user
identity or an Internet-facing rate limiter.

## Request budgets and outcomes

- The configured `MAX_REQUESTS_PER_RUN` (default 80) is shared by all provider
  tiers in a run; `SERPAPI_MAX_REQUESTS_PER_RUN` (default 8) also caps SerpApi.
- Missing credentials and exhausted/disabled budgets do not produce network calls.
  Outcomes include `skipped_no_token`, `skipped_no_routes`, `skipped_budget`,
  `completed`, `partial` and `failed`. Empty offers are not provider errors.
- The normal SerpApi daily guard checks committed run records and legacy real
  snapshots against the UTC day, including attempts returning no offers or
  provider errors. Travelpayouts-only attempts do not consume the SerpApi guard.
  The existing operator CLI `--force-serpapi` override remains explicit.
- This is not a hard monthly quota across external clients, overrides or crashes.
  Provider calls cannot be rolled back; an interrupted transaction may leave no
  committed attempt record. Keep the provider-side quota and monitoring enabled.

## Alert request and response

`POST /api/v1/alerts` accepts a JSON integer route ID in the positive PostgreSQL
integer range, a calendar date in `YYYY-MM-DD` not earlier than the server's
current date (same-day accepted), a nonblank token without internal whitespace
or control characters (max 255 characters), and a finite positive KZT threshold
in the range 0.01 through 9999999999.99 with at most two decimal places.
Decimal strings and JSON numbers are accepted for thresholds. Missing or inactive
routes return 404; invalid fields return 422. The response uses JSON numbers
for money and does not include the device token. Validation errors return the
field location and error type, not raw input or exception context.

## Transaction and diagnostic safety

Unexpected collection and alert persistence failures return a generic 500.
Alert rows are flushed, refreshed and serialized before committing, so a failure
in those steps rolls back the transaction. Failed collection transactions roll
back pending observations, run records and alert state; previous committed data
remains readable. A lost response after a successful commit is not a rollback.
CLI collection/status errors return a generic error with a nonzero exit code;
a committed collection with status `failed` also returns exit code 1. `completed`, `partial` and explicit skip outcomes retain exit code 0; inspect their status and error counters. The scheduled workflow preserves a generated summary even when the CLI fails. Daemon iteration failures are reported without raw exception text. SQLAlchemy
parameter rendering is disabled and HTTPX/HTTPCore request-level INFO/DEBUG logs
are suppressed by default. Do not enable raw request/response or SQL logging in
production. These measures do not replace deployment-level log/access controls
or secret storage. Actual push notification delivery is out of scope.

## Verification

Run `python -m unittest discover -s tests -v` from `backend`. For PostgreSQL,
run `tests/check_issue22_postgres.py` with `PYTHONPATH` set to the backend and
`ISSUE22_TEST_DATABASE` matching a dedicated empty local test database. The test
injects a real CHECK constraint failure after pending writes have been flushed,
then checks that valid history and alert state survive. No provider network
requests are made. Rerun the adapted offline VT-08/VT-11 diagnostics and attach
actual results to the review; production deployment/peer approval is separate.
