# Verification and evaluation plan

> **2 December 2026 update:** the October plan below is the preserved checkpoint baseline. The [December addendum](#2-december-2026-verification-and-evaluation-addendum) supersedes its implementation-status statements, not its historical evidence or original requirements.

**Status:** executed in part and updated 24 October 2026; student acceptance review pending.  
**Owner:** Bekbauly; reviewer: Dinmukhammed. **Related issue:** [#14](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/14).

## Purpose and acceptance rules

Verify the requirements through traceable evidence. A completed test run can contain failed acceptance checks. Use PASS for the tested condition, FAIL for a reproduced violation, PARTIAL for a limited layer, and NOT RUN for missing evidence. A mocked provider, SQLite check or Web demo does not establish live fare coverage, PostgreSQL deployment, native behavior or delivered push.

The detailed [results and reproduction commands](VERIFICATION_RESULTS.md), [backend JSON](evidence/backend-results-2026-10-24.json) and [Flutter evidence summary](evidence/flutter-results-2026-10-24.json) identify revisions and conditions. Preserve the evidence from failed checks when a later repair is verified.

## Requirements and test matrix

| Test | Requirements and expected behavior | Recorded status on 24 October |
| --- | --- | --- |
| VT-01 | FR-01: seed twice; 12 unique directional routes, reverse direction distinct | PASS in disposable SQLite |
| VT-02 | FR-02/09: future date accepted, past/malformed rejected; invalid collection horizon rejected | PASS for Flutter input and backend horizon; backend alert past-date check fails under VT-08 |
| VT-03 | FR-03/11, NFR-04: missing token, empty response, timeout and HTTP failure create no market quote | FAIL: all four return an unlabeled generated price; #20 |
| VT-04 | FR-04: histories isolate route and departure date and sort observations | Backend FAIL: requested date ignored; Flutter mocked filtering PASS; #21 |
| VT-05 | FR-05, NFR-01: preserve unknowns; equivalent instants agree; future source time flagged | Backend FAIL on three subchecks; Flutter metadata checks PASS; #20 |
| VT-06 | FR-12: replay does not create an independent source observation | FAIL: two rows for one replayed quote; #21 |
| VT-07 | FR-06: prior median excludes current; insufficient data explicit | Backend PARTIAL: empty case passes, prior median fails; Flutter prior median PASS; #21 |
| VT-08 | FR-07: positive threshold and valid route/date; invalid input returns 4xx | Backend FAIL: missing route 500, past date 200; Flutter local rule validation PASS; #22 |
| VT-09 | FR-08: logged delivery attempt, replay suppression and separate failure outcome | State-update suppression PASS only; real delivery NOT RUN and absent in code |
| VT-10 | FR-09/10/11: route/date flow, loading, empty/error/stale/single states, persistent local rules/favorites | PASS within Flutter Web/tests; native accessibility and real users NOT RUN |
| VT-11 | NFR-03/06: unauthorized collection rejected before work; finite request budget | FAIL: unauthenticated call writes 12 rows; authorized budget and secret-log audit NOT RUN; #22 |
| VT-12 | NFR-02: exact money/currency persistence and invalid values rejected | Backend FAIL: normalizer accepts negative/NaN/infinity; decimal DB migration NOT RUN; client hundredths checks PASS; #20 |
| VT-13 | NFR-04/05: reproducible setup, rollback and deployed storage/API readiness | PARTIAL: health, syntax, Web build and recorded environments; clean install/PostgreSQL/rollback NOT RUN |
| VT-14 | NFR-07: provisional history p95 <=2 s for 1,000 observations | Local PASS: p95 42.81 ms, 30 serial ASGI samples after 3 warmups; production acceptance NOT RUN |

## Executed verification

Backend revision `4c16b32647e9dc780eec368a4ce20f015986c539` was downloaded from GitHub and checked in an isolated Python 3.12.14 environment on Windows. Sixteen diagnostics completed: **6 PASS and 10 FAIL**. These counts refer to individual subchecks, not fourteen fully accepted requirements. Nine Python files parsed successfully. HTTP providers were mocked, credentials were placeholders, and the temporary SQLite database enabled foreign keys. No external provider requests or attempted external connections occurred.

Flutter revision `d14b0d8ae006b84e34b33470ba1b168849222057` passed **17 tests**, static analysis and a release Web build using Flutter 3.47.5/Dart 3.13.4. Browser checks at 390 by 844 pixels verified route/date selection, history, failure states and restoration of date, favorites and local tracking after reload. A widget check also exercised text scale 1.6. This is limited evidence, not an accessibility compliance finding. The previous 23 October diagnostic review is historical evidence; the results above are the newer check.

## Reproduction and defect handling

Run the committed offline runner against the exact backend revision using the documented dependencies and commands in VERIFICATION_RESULTS.md. It refuses external socket connections and writes a new JSON report. Expected backend failures are preserved as failures; exit code zero means the diagnostic run completed, not that acceptance passed. Inspect the summary.

Fix priorities are #20 source integrity and exact-money validation, #22 collection access and alert validation, then #21 history/identity/baseline consistency. Bekbauly implements backend repairs; Dinmukhammed checks the client contract. Rerun affected tests after each repair and retain the original evidence. Both students review before changing a task to Done. Do not trigger live collection while these gates fail.

## Evaluation protocol

After data-trust and access repairs, approve a finite pilot budget and a source-specific route/date list. Record collection outcome, source/cache status, request count, collection time, supplied source time, raw-response hash and distinct observation identity. Repeat fixed departure dates on later days; rolling horizons alone do not establish one flight's price trajectory. Missing results do not prove that no flight exists.

For a future price experiment, predict the next daily observation for a fixed route, departure and comparable context. Compare last observed price and prior median with the candidate on the same chronological cases. Fit features and baselines using earlier observations only; exclude synthetic data and replayed cached quotes from independent examples. Report MAE in KZT, sample count, coverage, span, horizons and missingness. Training and measured accuracy remain deferred until real distinct history supports a meaningful split. No minimum number of records alone guarantees suitability.

For usability, recruit 3–5 real participants and use a consistent route/date → history → local rule script. Record completion, errors, elapsed time and understanding of demo/freshness labels; anonymize answers and summarize changes. No participants or supervisor feedback have been supplied, so this study is NOT RUN.

## Outstanding acceptance gates

Remaining checks cover clean setup, PostgreSQL migration/rollback, source limits and permissions, fixed-date live coverage, native Android/iOS behavior, screen-reader and keyboard use, logged push delivery and retry/deduplication failures, and user/supervisor review. Gate the live-data pilot on #20/#21/#22. Gate public deployment on access control and configuration hygiene. Gate notification claims on actual delivery evidence. The checkpoint can present the verified demo and honest limitations while these MVP items remain open.

## 2 December 2026: verification and evaluation addendum

**Owner:** Bekbauly; reviewer: Dinmukhammed. **Status:** proposed update for Issue #14; review and integrated acceptance remain pending. Backend candidate: [a728abe](https://github.com/Swoksaar0/airfare-monitoring-kz/commit/a728abe52e593896d0762e9eaf4de8deac508388), comprising open PRs [#24](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/24), [#25](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/25), [#26](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/26). This is not a claim about main or a deployed revision. See [December results](VERIFICATION_RESULTS.md#2-december-2026-backend-repair-evidence).

### Updated requirement-to-evidence matrix

PASS below applies only to the named check on the specified test layer; PARTIAL means additional acceptance evidence is required. All existing FR/NFR IDs are retained. Backend checks use synthetic test fixtures and mocked providers; Flutter evidence remains the October revision unless a new test is explicitly recorded.

| Test | Requirements and expected outcome | December evidence / status | Remaining check and evidence to collect |
| --- | --- | --- | --- |
| VT-01 | FR-01: 12 unique directional routes, repeat seed adds none, inactive routes excluded | PASS seed/idempotence; active-route listing exercised | Confirm integrated route list and inactive exclusion against agreed scope |
| VT-02 | FR-02/09: select valid date, reject malformed/past input and invalid horizon | PASS backend horizon -1/0/61 -> 422; strict alert date tested under VT-08; October client checks | Repeat end-to-end route/date selection on integrated client; test server-date boundary and selected date persistence |
| VT-03 | FR-03/11, NFR-04: explicit provider outcomes, no fabricated prices | PASS mocked missing/empty/timeout/HTTP errors, invalid payloads, demo isolation, budget and run summaries | Controlled source pilot: record outcomes, quota, coverage and provenance; no live offers inferred from fixtures |
| VT-04 | FR-04: route/date isolation, collection order, required date | PASS mixed-date history and missing date rejection; backend fixture passes | Execute the same fixture in Flutter; verify live API history and empty state |
| VT-05 | FR-05, NFR-01: distinct timestamps, null unknowns, equivalent offsets, future/stale times excluded | PASS timestamp and freshness checks; unknown source metadata retained in tested cases | Audit real source semantics and carrier/flight unknown fields; confirm displayed labels in integrated client |
| VT-06 | FR-12: replay suppression and distinct later observations | PASS known replay, consecutive unknown-cache episode, returning price, legacy grouping; isolated PostgreSQL concurrency checks | Compare deployed data and concurrent scheduled runs; reconcile local/cloud identities before merging datasets |
| VT-07 | FR-06: prior-only median, sparse explicit result, verified versus observed assessment | PASS empty, constant, hand-calculable and expired/unknown histories; backend mobile contract fixture | Align Flutter assessment with backend; empirical forecasting is separate |
| VT-08 | FR-07: valid alert, invalid route/date/threshold/token rejected | PASS creation and validation; missing/inactive route 404 and invalid fields 422 covered | PARTIAL for FR-07 overall: server rule deactivation and ownership/management are not established |
| VT-09 | FR-08: qualifying delivery attempt, deduplication and failure outcome | PASS state-update suppression only (VT-09a); actual delivery NOT RUN | Implement/verify delivery separately; collect attempt IDs, outcomes and replay/failure checks without publishing device tokens |
| VT-10 | FR-09/10/11, NFR-08: route/date, errors, stale/demo labels, favorites, understandable UI | PARTIAL: 17 October Flutter tests, Web build and local persistence; backend separates demo and unverified observations | Repeat current Flutter fixture, real backend read flow, native restart, screen-reader/keyboard, and usability checks |
| VT-11 | NFR-03/06: reject unauthorized dispatch, finite provider budget, secret protection | PASS mocked authorization (both headers), per-run limits in four modes, normal daily SerpApi guard, sanitized API/CLI/SQL cases | Deployment credential/log audit, rate limits and operator configuration; daily guard is not an absolute quota after crashes/overrides |
| VT-12 | NFR-02: exact money and currency; reject invalid inputs | PASS Decimal boundary tests, invalid quotes/thresholds; isolated PostgreSQL migration and constraint evidence from #24 | Run migration preflight and apply on Neon under team control; verify representative round trips and currency values |
| VT-13 | NFR-04/05: reproducible setup, rollback and deployed readiness | PASS health and isolated SQLite/PG rollback checks; PARTIAL overall | Clean installation by reviewer, deployed migration/rollback procedure and backup restore exercise |
| VT-14 | NFR-07: provisional p95 <=2 s, 1,000 observations, declared conditions | PASS local SQLite/ASGI characterization, 30 serial samples after 3 warmups | Record separate Neon/deployed network measurements with concurrency and request conditions; no production SLA claim |

### Planned live-source evaluation (not an authorization to collect)

Use a source-specific, approved pilot budget; retain provider, directional route, departure date, comparable offer context, collection timestamp, supplied source timestamp, cache/demo flags, outcome and observation key. Measure (1) attempted slots and actual HTTP calls by source/day, (2) valid offers / attempted slots, (3) no-offer, error, budget-skip and missing-credential counts separately, (4) fraction of offers with known source time and verified freshness, (5) distinct observation groups and coverage of fixed departure dates across days. Record both UTC and Kazakhstan local-day reporting conventions. Do not interpret no-offer as proof of no flight. A successful cached observation is not proof of a fresh market price. Verify provider permissions/quotas and source accuracy separately. Do not combine local and cloud row counts as independent samples.

### Planned ML evaluation: time-based prediction protocol

The primary proposed target remains the next daily comparable price observation in KZT for a fixed route/departure/context. Evaluate each provider and freshness class separately; a cached-price forecast must be labeled as a forecast of observed cached prices, not an independently verified live fare. Do not substitute verified observations for unknown-source targets or use generated quotes. Preserve the source/collection distinction. This protocol is proposed for review; no model training or accuracy result is claimed.

1. **Freeze a dataset and audit it.** Export a read-only, sanitized snapshot and record cutoff UTC, schema version, source, SHA-256, extraction query and exclusion counts. Identify duplicate source keys, cache episodes, missing values, malformed amounts, comparable offer context, route/departure coverage, span of observation days and days-before-departure. A repeated observation or `seen_count` must not create multiple independent training labels. Preserve daily sightings for coverage metrics, not fabricated independent prices. Do not pool the two databases until identities and overlaps are reconciled.
2. **Construct examples causally.** For each eligible observation at time t, predict the next observed daily price in the same comparison group; retain only targets that satisfy the declared daily horizon (report dropped gaps). Features may include route, departure weekday/month, days to departure, provider, prior observed prices and past-only rolling statistics. Record earliest availability for every feature. Do not use later observations, future cache sightings, final min price, future passenger/booking information or target-derived aggregates. For time-limited data, report coverage rather than fill unobserved prices with future values.
3. **Check sufficiency before fitting.** Report independent labeled pairs, distinct observation days, per-route and per-departure support, valid examples per fold, missingness and freshness. Proposed initial screening rule: at least 30 distinct collection days and 100 independent eligible labeled pairs, plus at least 10 examples in each of validation/test for any reported stratum; these are provisional engineering floors, not a statistical guarantee. If a stable chronological split cannot be formed or comparable coverage is weak, publish descriptive analysis only; revisit thresholds with the supervisor. Report small strata as insufficient rather than extrapolate.
4. **Split by time, not randomly.** Fix UTC cutoffs by distinct collection days (proposed earliest 60% train, next 20% validation, last 20% held-out test). Require feature and label times to be before the end of their assigned window; discard boundary-crossing pairs. Never let the same source observation/cache episode occur on both sides as independent examples. Fit encoders, scalers, imputers and model parameters on train only. Select hyperparameters on validation; freeze before a single test evaluation. Optional expanding-window backtests within development data; report cutoffs and support. A separate grouped holdout of unseen departure cohorts can test generalization, and must not be confused with the temporal evaluation.
5. **Compare on the same cases.** Baseline A: last eligible observed price (persistence). Baseline B: prior-only median of eligible observations in the same group. Candidate: simple regularized linear regression or a small tree-based regressor, chosen on validation. Do not train or choose a more complex model unless sufficient history exists. Report missing-baseline coverage and a common evaluable-case comparison; all baselines and candidates must receive only information available at prediction time.
6. **Measure outcomes.** MAE = mean absolute error in KZT (primary); RMSE = square root of mean squared error in KZT (secondary); report signed mean error, N, coverage, actual time horizon, route/source strata, cutoffs, exclusions and uncertainty (e.g. block bootstrap by observation day if enough days). Proposed success condition: lower held-out MAE than persistence on the same cases, with RMSE and coverage reported; no guaranteed accuracy threshold is asserted. If improvement is absent or inconclusive, retain the simpler baseline and report the result honestly.
7. **Archive reproducibility evidence.** Save the dataset manifest/hash (not credentials or restricted raw data), feature schema, exact code revision, dependency versions, split cutoffs, seed, evaluation commands and metrics JSON. Do not advertise a purchase recommendation or deployed ML capability until independently evaluated and reviewed.

### Remaining acceptance and measurement gates

- Client: reuse the backend fixture from #25 in Flutter, confirm `provider` and date/history semantics, real API and native behavior; owner Dinmukhammed.
- Production: review #24–#26 in order, apply #24 migrations under the team's agreed rollout and verify `main`/Neon revision, retry/rollback and deployed performance. Owner Dinmukhammed with Bekbauly; no production change is part of this documentation update.
- Backup/data: verify local backup restoration into a separate database, reconcile dataset provenance and record the cloud pilot budget; owner Bekbauly.
- Human: execute the existing 3–5 participant usability protocol, obtain real supervisor feedback and peer review. Report task success fraction, time, error counts and freshness-label comprehension, not invented measurements.
- Issue #14 can be reviewed as a measurable plan with traceable existing checks and explicitly planned experiments. It is not necessary to finish the entire MVP or train a model merely to review this plan. The deliverable link and the other student's review are still required for Done.
