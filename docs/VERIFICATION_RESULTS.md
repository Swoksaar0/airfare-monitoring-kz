# Verification results recorded on 24 October 2026

> **Historical record:** the October findings and environment below are preserved unchanged. See the [December repair evidence](#2-december-2026-backend-repair-evidence) for the newer candidate; neither record alone establishes production acceptance.

The Flutter Web prototype passes its recorded client checks. The backend is not ready for trustworthy live-data collection: the offline diagnostic run completed with 6 passed and 10 failed conditions. These are test outcomes, not six accepted system requirements. No external provider requests were made. A future repaired run must retain this original evidence.

## Revisions and conditions

- Backend/main: `4c16b32647e9dc780eec368a4ce20f015986c539`; downloaded source hashes appear in [backend JSON](evidence/backend-results-2026-10-24.json).
- Flutter: `d14b0d8ae006b84e34b33470ba1b168849222057`; [test sources](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/d14b0d8ae006b84e34b33470ba1b168849222057/mobile/test) and [summary](evidence/flutter-results-2026-10-24.json).
- Backend execution: 2026-10-24T10:18:47.300506+00:00; Python 3.12.14, Windows 11, disposable SQLite with foreign keys; ASGI TestClient in process. Provider HTTP was mocked; real tokens/device IDs were not used. External socket connections were guarded, with zero blocked external attempts.
- The ASGI performance measurement uses one serial client, 1,000 synthetic rows, 3 warmups and 30 measured requests: nearest-rank p95 42.81 ms; median 14.15 ms. This excludes production networking, TLS, provider calls, load/concurrency and PostgreSQL. The provisional 2 s target is not production acceptance.
- Test-client deprecation warning: the installed Starlette stack warns about its httpx TestClient path. Tests completed; dependency compatibility should be reviewed before upgrading.

## Backend outcomes

| ID | Diagnostic | Outcome | Actual result |
| --- | --- | --- | --- |
| VT-01 | Unique idempotent route seed | PASS | 12 unique routes; second seed adds zero |
| VT-13a | Health endpoint | PASS | HTTP 200 |
| VT-07a | Empty analytics | PASS | INSUFFICIENT_DATA |
| VT-02a | Collection horizon validation | PASS | All three invalid horizons return 422 |
| VT-03 | Missing and failed provider responses | FAIL | Missing/empty/timeout/error each return generated price |
| VT-05a | Departure is not source observation time | FAIL | Departure is mapped to found_at |
| VT-05b | Equivalent UTC and offset timestamps | FAIL | Same instant loses offset; 50 h quote wrongly fresh |
| VT-05c | Unknown and future source metadata | FAIL | Unknown source time invented; future accepted as fresh |
| VT-11 | Operator authorization | FAIL | No authorization; 12 snapshots written |
| VT-08 | Alert input validation | FAIL | Missing route 500; past date 200; negative threshold 422 |
| VT-06 | Replayed source observation | FAIL | Replay creates two rows |
| VT-09a | Repeated threshold state update suppression | PASS | First qualifying state update 1; replay 0; not push delivery |
| VT-04 | History departure-date isolation | FAIL | Two departure dates returned |
| VT-07b | Prior median excludes current | FAIL | Median 15000; expected prior-only 10000 |
| VT-12a | Reject invalid quote money | FAIL | Negative, NaN and infinity accepted |
| VT-14-local | Local history latency characterization | PASS | p95 42.81 ms; median 14.15 ms; local SQLite only |

The nine Python source files also passed syntax parsing. Exact monetary database persistence, secret-log auditing, rollback, real push delivery, PostgreSQL setup and a clean installation are not established. Source integrity failures map to [#20](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/20), history/baseline failures to [#21](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/21), and authorization/alert validation to [#22](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/22).

## Flutter outcomes

Flutter 3.47.5 / Dart 3.13.4: 17 tests passed, static analysis reported no issues, and the release Web build succeeded. Eight model/API tests cover prior median, exact hundredths, invalid amounts, metadata, demo isolation, route/date filtering, HTTP error and past date. Five preference tests cover recreation, independent dates, mode isolation, rapid writes and corrupt storage. Four widget tests cover threshold management, distinct data/error states, date validation, search/favorites and a narrow layout with text scale 1.6.

Browser inspection at 390 by 844 verified date, favorite and rule restoration after page reload and distinguished missing/error states. Rules remain device-local; a saved rule is not a server alert or delivered notification. No live market price, forecast accuracy, native build or usability study is established. Full Flutter checks were performed during the preceding prototype update on 24 October; this results document records those checks rather than claiming another rerun.

## Reproducing the backend diagnostics

Obtain the declared backend revision in a separate checkout. In the documentation checkout, create a disposable environment and install the pinned verification dependencies. This is an offline diagnostic script, not a production collector. Do not supply real tokens. Example commands are from the documentation repository root; substitute the actual backend checkout path.

```sh
python -m venv .verification-venv
# Activate .verification-venv using your platform's normal command.
python -m pip install -r docs/evidence/backend-check-requirements.txt
python docs/evidence/check_backend.py --backend-root /path/to/backend-checkout/backend --source-commit 4c16b32647e9dc780eec368a4ce20f015986c539 --output backend-results-local.json
```

The runner reads the supplied backend source and uses a temporary DB. `source-commit` is a declared identifier; compare file hashes with the published JSON to verify that it matches. External sockets are rejected except loopback used by Windows asyncio. Exit code zero means the run completed; inspect FAIL counts. Current source is expected to reproduce failures. Rerun after repairs with the new revision and output filename. Fresh installs and PostgreSQL are separate checks, not implied by the recorded environment.

## Unexecuted human and deployment checks

No real user discussions or supervisor comments are supplied. Do not fill completion rates, participant counts or approval with demonstration values. Native Android/iOS, screen-reader behavior, controlled live coverage, source permission/quotas, server alert delivery, production performance and chronological ML accuracy remain unverified. See [the plan](VERIFICATION_PLAN.md) and [management register](PROJECT_PLAN.md) for owners and release gates.

## 2 December 2026: backend repair evidence

Candidate revision: [a728abe](https://github.com/Swoksaar0/airfare-monitoring-kz/commit/a728abe52e593896d0762e9eaf4de8deac508388) (PR #26 based on #25 and #24). The final local checks were executed on the working tree immediately before this commit, followed by staging the eight expected files and pushing the commit. Do not claim that the changes are already merged or deployed. The original October report remains unchanged. The updated diagnostic runner preserves the 16 diagnostic IDs but corrects the mocked HTTP error type, required departure-date parameter and distinct performance fixtures; it is not a byte-identical rerun of the old runner.

### Recorded local execution

| Evidence | Revision / conditions | Outcome |
| --- | --- | --- |
| Python regression suite | Final #22 working tree, Windows, disposable SQLite, provider mocks | 56/56 PASS (6.537 s) |
| Adapted diagnostic runner | Same working tree; in-process ASGI, disposable SQLite, mocked HTTP | 16 PASS / 0 FAIL |
| PostgreSQL concurrency | Earlier #21 working tree, dedicated local test DB, mocked providers | 3/3 checks including database isolation |
| PostgreSQL rollback | Final #22 working tree; dedicated local PostgreSQL 16 container, injected constraint failure | 4/4 checks including database isolation; alert insert, single and travelpayouts collection rollback preserve existing data |
| Exact-money / migration | Earlier #20 isolated PostgreSQL checks | Local migration/constraint and Decimal boundary evidence; production migration not asserted |
| Flutter | October revision d14b0d8a, not retested in this repair cycle | 17 tests / Web build from October; integrated contract NOT RUN |

Original repair evidence: [PR #24](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/24), [PR #25](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/25), [PR #26](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/26), including [the attached pre-commit diagnostic JSON](https://github.com/user-attachments/files/35755249/issue22-final-results.json). Local console output supplied by Bekbauly confirms the results above. These are observations from separate test runs, not additive counts of unique system requirements.

### Adapted diagnostic outcomes compared with the October checkpoint

| ID | October | December working-tree result | Actual December condition |
| --- | --- | --- | --- |
| VT-01 | PASS | PASS | 12 unique routes; second seed adds 0 |
| VT-13a | PASS | PASS | Health HTTP 200 |
| VT-07a | PASS | PASS | INSUFFICIENT_DATA |
| VT-02a | PASS | PASS | Invalid horizons -1/0/61 all HTTP 422 |
| VT-03 | FAIL | PASS | Missing token, empty, timeout, HTTP error all return no quote |
| VT-05a | FAIL | PASS | Source time is not substituted with departure time |
| VT-05b | FAIL | PASS | UTC/offset equivalent; 50 h old quote not fresh under 48 h threshold |
| VT-05c | FAIL | PASS | Unknown time not invented; unknown airline null; future not fresh |
| VT-11 | FAIL | PASS | Unauthorized HTTP 401; separate tests assert no dispatch/writes |
| VT-08 | FAIL | PASS | Valid 200; negative 422; unknown route 404; past date 422 |
| VT-06 | FAIL | PASS | Replayed quote leaves 1 stored row |
| VT-09a | PASS | PASS | First threshold state update 1; repeat 0; no push delivery tested |
| VT-04 | FAIL | PASS | Only requested departure date returned |
| VT-07b | FAIL | PASS | Prior median 10000 KZT excludes current 20000 KZT |
| VT-12a | FAIL | PASS | Negative, NaN and infinity rejected |
| VT-14-local | PASS | PASS | 1,000 distinct rows; p95 89.62 ms, median 55.24 ms |

The December latency is nearest-rank p95 for 30 measured serial requests after 3 warmups. Both October and December measurements passed the provisional local 2,000 ms target. Different code and fixtures mean the timings do not establish a performance improvement or regression on production infrastructure. Deprecation warnings about the Starlette TestClient path and pip notices were non-fatal.

### Reproducing the repaired diagnostics

Keep the original `docs/evidence/check_backend.py` and the October JSON for historical reproduction. Use [check_backend_current.py](evidence/check_backend_current.py) for the repaired backend. Run against an exact clean checkout of `a728abe52e593896d0762e9eaf4de8deac508388` with that revision's backend dependencies; record versions and source hashes in the output. Do not pass real credentials or connect to Neon. The runner creates a temporary SQLite DB, mocks provider calls and blocks non-loopback socket connections. Its exit code is nonzero if any recorded check fails. Also inspect the JSON summary and revision; zero exit code is not evidence of production readiness.

```sh
python docs/evidence/check_backend_current.py --backend-root /path/to/clean-backend-checkout/backend --source-commit a728abe52e593896d0762e9eaf4de8deac508388 --output docs/evidence/backend-results-2026-12-02.json
```

The actual rerun report, when generated, is stored as [backend-results-2026-12-02.json](evidence/backend-results-2026-12-02.json). It is separate from the pre-commit report linked in #26; use its own timestamp and timing rather than the earlier numbers above. The `--source-commit` argument is declared metadata: verify the checkout HEAD and clean working tree before running and retain the source hashes. The documentation branch itself is not the repaired backend checkout.

Additional reproducible backend checks: `python -m unittest discover -s tests -v` from the repaired backend directory; `tests/check_issue21_postgres.py` and `tests/check_issue22_postgres.py` in separate dedicated empty local PostgreSQL databases, following their isolation guards and the backend history/security contracts. These tests are not safe to run on production data. A new regression or PostgreSQL run needs its own console or machine-readable record; do not relabel earlier logs as new results.

### Collection and evaluation boundary

Reported local collector run on 2 December (21:27–21:30 Kazakhstan time): 12 routes x 30 dates (3 December–1 January), 360 requests, 215 new snapshots and 145 duplicates; 1,259 physical snapshots and 2,004 daily observations afterward. This is evidence from the separate legacy local collector, not the #26 candidate or deployed Neon. Unknown source time and repeated cached prices limit interpretation; no claim about independent samples or live market accuracy. Cloud collection is separately maintained by Dinmukhammed; counts must not be summed without reconciliation. No forecast, real push delivery, backup restore, current integrated Flutter/native test, production migration or user/supervisor review is asserted here. See the [updated evaluation plan](VERIFICATION_PLAN.md#2-december-2026-verification-and-evaluation-addendum) for proposed measurements and remaining gates.
