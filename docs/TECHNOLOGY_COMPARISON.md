# Technology comparison and selection rationale

**Status:** proposed decisions for peer/supervisor review, 23 October 2026.  
**Related issue:** [#11](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/11).

> The October comparison below is preserved as historical evidence. For the current candidate stack, consistent criteria and pending review gates, see the [2 December update](#2-december-2026--technology-decision-update).

Compare **three key decisions with three candidates each**. Capabilities below come from official documentation; project fit, migration effort and the resulting choices are engineering judgments based on this repository. No competing implementation, speed test, learning-time measurement or cost benchmark was performed.

## Decision T1 — mobile client

Requirements: route/date input and history (FR-01/02/04), clear demo/error states (FR-09/11), reproducible verification (NFR-05), and a path to Android first.

| Candidate | Documented model | Fit for this project | Trade-off / work required |
| --- | --- | --- | --- |
| **Flutter / Dart — selected** | Shared application code with mobile and Web targets; platform features may require plugins/native integration [F1] / [F2] | Existing Dart source, Material UI, a Web build and 17 passing tests provide a checked starting point | Native build environments and device testing remain necessary; a successful Web build does not verify Android/iOS behavior |
| React Native / JavaScript or TypeScript | React components use Android/iOS native capabilities; native modules/components cover platform integration [R1] / [R2] | Viable for the same route/history/notification scenarios | Would replace the current Dart client and require verifying native libraries; migration effort is inferred, not measured |
| Kotlin Multiplatform, optionally Compose Multiplatform | Can share selected logic and, with Compose, UI; native UI is also possible [K1] | Viable if Kotlin/shared-domain or native-UI integration becomes a priority | Requires choosing a sharing boundary and establishing its platform/build setup; no KMP prototype was implemented here |

**Rationale:** retain Flutter because a checked Dart prototype already exists and the selected requirements do not demonstrate a need to discard it. This is a project-specific reuse decision, not a claim that Flutter is universally faster or more accurate. The HTML sketch is a visual reference, not an alternative application framework.

**Acceptance before treating this decision as validated:** Dinmukhammed reviews the screens and build workflow; both students verify the route/date API contract. Configure the Android SDK and test on a real/emulated target. Only plan an iOS deliverable after establishing the required macOS build environment and device workflow [F2].

## Decision T2 — backend framework

Requirements: typed route/date/threshold inputs, explicit provider outcomes (FR-03/07), API traceability, controlled collection (NFR-03), and repeatable checks (NFR-05).

| Candidate | Documented capability | Fit for this project | Trade-off / work required |
| --- | --- | --- | --- |
| **FastAPI / Python — selected** | Python type-based validation, OpenAPI/JSON Schema, interactive API docs and dependency injection [B1] | Existing backend/collector code can evolve without changing language/framework | The current app still needs collection authorization, truthful source handling and DB validation; framework features do not enable these automatically |
| Django + Django REST framework / Python | Serialization, authentication policies, browsable API and viewsets/routers [B2] | A reasonable alternative if the project needs more Django-centered model/account administration | Would require adapting the existing API/model organization; no Django implementation or migration estimate was measured |
| Express / Node.js | Minimal web/API framework with routing and middleware [B3] | A reasonable choice for a JavaScript/TypeScript server | Schema validation, API contracts and data-access components need explicit choices; replacing the Python backend would add integration/migration work in this project |

**Rationale:** keep FastAPI for the existing small JSON API and Python data/analysis pipeline. Prefer documented DTOs and error outcomes over a framework rewrite. This does not settle scheduling, source permission, credentials, deployment or push delivery; each requires separate implementation and verification.

**Acceptance:** verify validation/authorization with mocked outcomes, map missing records to client errors, and run storage/deployment checks. Current successful offline diagnostics are not proof of trustworthy live data.

## Decision T3 — observation storage

Requirements: exact money and currency (NFR-02), route/date history (FR-04), observation identity (FR-12), and recoverable writes (NFR-04).

| Candidate | Documented storage model | Fit for this project | Trade-off / work required |
| --- | --- | --- | --- |
| **PostgreSQL — selected for the shared backend** | Exact numeric types and CHECK/UNIQUE/foreign-key constraints [D1] / [D2] | Matches existing relational Route → PriceSnapshot/PriceAlert models and Compose configuration | Requires a running DB service, migrations and tested backup/restore; existing Float fields do not become exact money simply because PostgreSQL is selected |
| SQLite — retain for isolated tests / a small local pilot | Embedded storage; local application use is a primary fit; client/server systems suit some centralized/concurrent workloads better [D3] | Disposable tests and a low-overhead, serialized local collector are viable uses | SQLite is not ruled out for a small backend. Revisit only if measured access/concurrency needs justify a shared DB service |
| MongoDB | Embedding/references, schema validation and transaction options [D4] | Flexible provider response documents could fit a document model | Our relational access pattern and existing SQLAlchemy models would need redesign; references, growth and consistency need deliberate handling. This is not a claim that MongoDB lacks transactions |

**Rationale:** retain the repository's PostgreSQL direction for a shared service while keeping SQLite as a useful test/pilot tool. No measured workload proves that PostgreSQL is required for 10–15 directions. The choice follows current schema/reuse and anticipated shared access; revisiting it is legitimate if the pilot supports a simpler deployment.

**Implementation consequences:** choose an exact money representation and currency rules; define observation identity carefully so an identical cached quote is not mistaken for a new independent observation. Test constraints, timezone handling and failure rollback. These are planned changes, not an applied migration.

## Decision summary and current evidence

| Decision | Selected | Evidence currently available | Still required |
| --- | --- | --- | --- |
| T1 | Flutter/Dart | Source in mobile/, static analysis, 17 tests, Web release build and browser persistence checks | Native builds, real API integration, screen-reader/user checks and delivered push |
| T2 | FastAPI/Python | Published endpoints and mocked/offline API diagnostics | Data-trust fixes, authorization, real source pilot, production deployment |
| T3 | PostgreSQL for shared backend; SQLite for isolated tests | ORM/Compose configuration; disposable SQLite used in review | PostgreSQL deployment/migrations and integrity/recovery checks |

The listed checks verify parts of the selected implementation, not a comparative benchmark against the alternatives. The required scientific literature review remains separate.

## Revisit triggers and review

- Revisit T1 if native integrations or device results reveal a requirement that the chosen client cannot reasonably meet.
- Revisit T2 if administration/authentication requirements materially change the server scope.
- Revisit T3 after measuring pilot write/read patterns and deployment effort; do not add distributed infrastructure merely to make the project appear larger.
- Dinmukhammed reviews mobile implications; Bekbauly reviews backend/data implications; both record agreement and any supervisor changes. Review has not yet been recorded.

## Official references

Reviewed 23 October 2026. Documentation supports capability claims; it is not counted as scientific publication evidence.

- [F1 — Flutter FAQ: language, shared targets and plugins](https://docs.flutter.dev/resources/faq).
- [F2 — Flutter setup: target platform environments](https://docs.flutter.dev/install/custom).
- [R1 — React Native core/native components](https://reactnative.dev/docs/next/intro-react-native-components).
- [R2 — React Native native modules/components](https://reactnative.dev/docs/0.85/native-platform).
- [K1 — Kotlin Multiplatform sharing options](https://kotlinlang.org/docs/multiplatform/build-ios-android-app.html).
- [B1 — FastAPI features](https://fastapi.tiangolo.com/features/).
- [B2 — Django REST framework](https://www.django-rest-framework.org/).
- [B3 — Express](https://expressjs.com/).
- [D1 — PostgreSQL 16 numeric types](https://www.postgresql.org/docs/16/datatype-numeric.html).
- [D2 — PostgreSQL 16 constraints](https://www.postgresql.org/docs/16/ddl-constraints.html).
- [D3 — Appropriate uses for SQLite](https://www.sqlite.org/whentouse.html).
- [D4 — MongoDB data-modeling practices, consistency and validation](https://www.mongodb.com/docs/manual/data-modeling/best-practices/).

[F1]: https://docs.flutter.dev/resources/faq
[F2]: https://docs.flutter.dev/install/custom
[R1]: https://reactnative.dev/docs/next/intro-react-native-components
[R2]: https://reactnative.dev/docs/0.85/native-platform
[K1]: https://kotlinlang.org/docs/multiplatform/build-ios-android-app.html
[B1]: https://fastapi.tiangolo.com/features/
[B2]: https://www.django-rest-framework.org/
[B3]: https://expressjs.com/
[D1]: https://www.postgresql.org/docs/16/datatype-numeric.html
[D2]: https://www.postgresql.org/docs/16/ddl-constraints.html
[D3]: https://www.sqlite.org/whentouse.html
[D4]: https://www.mongodb.com/docs/manual/data-modeling/best-practices/

## 2 December 2026 — technology decision update

**Status:** engineering decision proposal for peer review (Issue #11), not final acceptance. The October comparison and references above are retained as checkpoint history. This update supersedes their implementation-status statements, not their historical evidence. It does not close the architecture (#12), parser documentation (#10), deployment, or ML evaluation work.

### Evidence boundary and common criteria

- Documentation baseline: `fa4bb476fad98656ac24253ee92c4d135c6fd6ff` (PR #28), incorporating the verification update in PR #27. The October documentation is still in draft PR #18.
- Backend candidate: [`a728abe`](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/a728abe52e593896d0762e9eaf4de8deac508388), the head of PR #26, includes the dependent repairs in PRs #24 and #25. These changes are not yet a merged production release. The [December verification evidence](VERIFICATION_RESULTS.md#2-december-2026-backend-repair-evidence) records 56 passing Python tests, 16 passing adapted offline diagnostics, and isolated PostgreSQL concurrency/rollback checks. The latest local diagnostic p95 was 95.49 ms, not a production latency measurement.
- Mobile baseline: [`d14b0d8`](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/d14b0d8ae006b84e34b33470ba1b168849222057/mobile) in draft PR #19; October evidence includes 17 passing tests and a Web build. The updated backend fixture exists, but integrated client verification remains pending.
- Cloud collection configuration is present in `neon.ts`, `functions/dispatch.ts` and `.github/workflows/collect_prices.yml`. The review inspects configuration and code, not the actual Neon account, costs, uptime, or current database contents. No live provider calls or comparative benchmark were performed for #11.

The same qualitative criteria are applied to every candidate below: **requirements fit** (correctness and necessary capabilities), **team fit / reuse** (existing code and demonstrated work, not unmeasured skill ratings), **deployment and resources** (infrastructure, access, and operating effort), and **maintenance / trade-offs** (tests, integration, migration and risks). The criteria are not weighted numerically because the team has not agreed weights or measured comparable implementations. All resource/cost judgments are relative engineering assessments, not quoted prices or guarantees of a free service.

### T1–T3 — common-criteria comparison

| Decision and candidate | Requirements fit | Team fit / reuse | Deployment and resources | Maintenance / trade-offs |
| --- | --- | --- | --- | --- |
| T1 **Flutter/Dart — retain** | Route/date forms, history, local preferences and cross-platform UI | Reuses verified Dart prototype; Dinmukhammed owns client | Existing Web build; Android SDK and iOS environment/device testing still needed | Reuse UI and HTTP models; test native integrations and accessibility [F1/F2] |
| T1 React Native | Comparable mobile UI and native integrations | Replaces Dart with JS/TS; no prototype here | Native build tooling and dependency setup needed | Reimplement screens and verify library compatibility [R1/R2] |
| T1 Kotlin Multiplatform | Shared logic, optional shared UI; native interop | No KMP prototype here; sharing boundary must be designed | Platform build environments and Kotlin tooling | Extra integration/design effort for a rewrite [K1] |
| T2 **FastAPI/Python — retain** | Typed request/response contract, provider adapters, analytics | Reuses Python collector, tests, schemas and models; Bekbauly owns backend | Python 3.12 workflow and ASGI service; persistent API hosting is a separate decision | One Python data pipeline; explicitly maintain auth, validation, migrations and monitoring [B1] |
| T2 Django + DRF | Serializers, APIs and administration | Python knowledge transfers; API/ORM adaptation required | Python web deployment plus configuration | Useful if account/admin needs expand; framework migration and retests [B2] |
| T2 Express | HTTP API and middleware | JS/TS server rewrite; Python analytics still needs integration or replacement | Node runtime and chosen validation/data libraries | More cross-language integration for current project; not a measured performance disadvantage [B3] |
| T3 **PostgreSQL — shared store** | Exact numeric amounts, relational constraints, concurrent transactions | Existing SQLAlchemy relational models and Compose | Managed Neon or local PostgreSQL; credentials, connectivity, backup and migration work | Preserve schema and integrity; validate concurrency and restoration on target [D1/D2, U1] |
| T3 SQLite | Local relational persistence, suitable for isolated tests | Reuses much ORM code; disposable checks already use it | Embedded file; no standalone database service | Keep for tests/fallback; different concurrency and numeric enforcement mean PG tests still required [D3] |
| T3 MongoDB | Document data and transactions with deliberate modeling | Requires redesign of relational queries/schema | Separate document database and access setup | Schema validation and relationships need explicit handling; no MongoDB benchmark here [D4] |

**Decision:** retain Flutter, FastAPI and PostgreSQL. The primary evidence is working project artifacts and lower replacement effort; no competitor implementation was timed. The candidate backend now uses Pydantic validation, SQLAlchemy and `Numeric(12, 2)`/Decimal money, rather than the October floating-point design. Issue #20 includes integrity migrations; #21 defines route/date observation identity and transaction-scoped PostgreSQL serialization; #22 defines finite request budgets and rollback behavior. Verify actual existing schema and apply reviewed migrations before accepting shared deployment. SQLite success alone cannot establish those PostgreSQL guarantees.

### T4 — PostgreSQL deployment (not a new database engine)

| Candidate | Requirements fit | Team fit / reuse | Deployment and resources | Maintenance / trade-offs |
| --- | --- | --- | --- | --- |
| **Neon-managed PostgreSQL — shared collection target** | Shared relational history for collector/API | Existing configuration supports PostgreSQL URLs and optional direct migration URL | Managed service and network connection; account limits and retention depend on plan | Less host administration; verify connection mode, permissions, recovery, outages and billing [U2] |
| Local PostgreSQL / Docker — retain for development and isolated pilots | Same relational engine and controlled local testing | Existing Compose setup uses PostgreSQL 16 | Requires running machine, Docker, disk and local backups | Team owns updates and restores; not a continuously reachable shared service by itself |
| Self-managed remote PostgreSQL | Shared relational store, controllable deployment | SQLAlchemy and schema can be reused | Requires maintained host, secured network, storage and monitoring | More operational responsibility; consider if managed-service constraints justify it |

Neon and PostgreSQL are complementary choices, not competing database products. The candidate `backend/app/database.py` uses a runtime engine and can select an optional direct engine for migrations when the URL identity checks match. A transaction pooler does not provide persistent session state [U2]; test transaction-scoped locks and migration execution against the actual target. Do not assume that local dumps restore to the cloud unchanged. Check schema and deduplication semantics before combining independent pilot data; retain source provenance and verify restore into an isolated target [U1]. No cloud migration or backup restoration is performed by this document.

### T5 — scheduled collection execution

| Candidate | Requirements fit | Team fit / reuse | Deployment and resources | Maintenance / trade-offs |
| --- | --- | --- | --- | --- |
| **Neon schedule + GitHub Actions dispatch — current shared configuration** | Repeated batch jobs, manual rerun and job records | Reuses Python CLI and existing workflow; dispatcher is TypeScript | External schedule, GitHub runner and database/provider credentials | Two-service dependency; observe dispatch and completed collection separately; monitor quotas and missing slots |
| GitHub Actions native `schedule` | Scheduled jobs using same CLI | Smaller configuration, removes dispatcher | Hosted runner and GitHub scheduling | Scheduled events can be delayed; no fixed-time completion guarantee [U3] |
| Local Windows Task Scheduler / long-running CLI | Periodic local pilot and troubleshooting | Reuses Python CLI and local database | Depends on machine uptime, network, power and local storage | Local backup and failure monitoring needed; avoid uncoordinated duplicate writes or quota use |

The checked shared configuration schedules at 04:23, 10:23, 16:23 and 22:23 UTC (09:23, 15:23, 21:23 and 03:23 UTC+5). `functions/dispatch.ts` verifies trigger delivery and dispatches `collect_prices.yml` for `main` in hybrid mode. The workflow calls `python -m app.cli collect`; if no database URL is configured it uses a SQLite artifact fallback, not the shared store. An accepted dispatch is not evidence that a collection completed. This is a batch execution path, not a continuously hosted FastAPI endpoint. Do not change the scheduler solely for this documentation issue.

The candidate defaults are 80 total provider requests per run and 8 SerpApi requests per run; the normal daily SerpApi guard checks committed attempts. Travelpayouts cached observations and SerpApi benchmarks have different provenance. The 48-hour freshness window is a project policy and cannot turn an unknown source timestamp into a current quote. Explicit force, interrupted runs and other clients can exceed a daily/monthly budget; confirm provider-side quotas and permissions before any change. No claim of full airline coverage or multi-week reliability is made. See the [candidate security contract](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/a728abe52e593896d0762e9eaf4de8deac508388/backend/SECURITY_CONTRACT.md).

### T6 — analytics technology (proposed experiment stack)

| Candidate | Requirements fit | Team fit / reuse | Deployment and resources | Maintenance / trade-offs |
| --- | --- | --- | --- | --- |
| **Python descriptive statistics and simple baselines — retain first** | Median/linear assessment; persistence and prior median as planned forecast baselines | Existing Python analytics; no additional ML service | Small CPU workload; reproducible offline scripts | Explicit insufficient data; descriptive comparisons are not measured forecasts |
| **scikit-learn — proposed first learned-model toolkit** | Regression and tree ensembles; preprocessing and evaluation utilities | Compatible with Python; not in current backend requirements | Add only to an isolated experiment environment at first | Version preprocessing and training; date-grouped temporal splits with training-only transforms [U4] |
| PyTorch / deep sequence models — defer | Candidate GRU or other sequence experiments | New model code and training workflow required | Higher complexity; resource need depends on model/data | Only compare after data sufficiency; no claimed superiority or trained artifact |

The proposed ML experiments follow [Issue #14](VERIFICATION_PLAN.md#2-december-2026-verification-and-evaluation-addendum) and [Issue #13](LITERATURE_BACKEND_REVIEW.md). Evaluate on the same eligible time-ordered cases with MAE/RMSE in KZT, coverage and sample counts. Missing labels, repeated cached sightings and future-only information cannot be treated as independent available examples. There is no measured forecast accuracy or selected trained model yet; choosing a toolkit for experiments is not a deployment decision.

### Proposed component interaction and integration agreement

| Interface | Contract / responsibility | Status and review gate |
| --- | --- | --- |
| Flutter → FastAPI | HTTP/JSON through `http`; configure API base URL outside UI logic; never place operator/provider/DB credentials in the client [U5] | Existing client/prototype, candidate server contract; verify real integration and platform transport/security configuration |
| Flutter → history/analytics | `GET /api/v1/routes/{route_id}/history?departure_date=YYYY-MM-DD&only_fresh=false` for observed history; `GET /api/v1/routes/{route_id}/analytics?departure_date=YYYY-MM-DD` for assessment | Backend requires date and distinguishes observed vs verified prices; client must preserve nulls, source, empty/error states and JSON money representation |
| Flutter → alert API | `POST /api/v1/alerts` with valid route, date, device token and threshold; no operator collection key in mobile app | Candidate server validates inputs; device-local rules are not delivered push; confirm alert flow, authorization scope and native delivery separately |
| Scheduler → collector → provider | Authenticated workflow dispatch, Python CLI; provider requests subject to explicit budgets | Shared configuration present; acceptance requires run records, controlled pilot and fault monitoring |
| Collector / API → PostgreSQL | Server-side connections, transactional writes, route/date and provenance-preserving reads | Local PG and offline regression evidence; deployed schema, pooled operation and recovery remain gates |
| Offline ML → future backend | Read-only sanitized export, reproducible temporal evaluation, versioned model/feature contract only if candidate improves on baselines | Planned; no training, inference endpoint or production model in this issue |

The backend contract and fixture are available at [`backend/HISTORY_CONTRACT.md`](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/a728abe52e593896d0762e9eaf4de8deac508388/backend/HISTORY_CONTRACT.md) and [`backend/tests/fixtures/issue21_mobile_contract.json`](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/a728abe52e593896d0762e9eaf4de8deac508388/backend/tests/fixtures/issue21_mobile_contract.json). Neither substitutes for native integration evidence. The collection workflow is not a public API host; select and validate the persistent API service later. Detailed diagram revision remains Issue #12.

### Decision record and acceptance gate

Proposed by the backend workstream for review, 2 December 2026. Retain the core stack and current collection configuration; prefer minimal changes while gathering comparable observations. Revisit hosting/scheduling if measured missed slots, recovery failures, actual service limits or costs warrant it. Revisit ML only after the #14 data-sufficiency gate. Revisit framework decisions if new requirements cannot be met reasonably by the existing implementation.

- [ ] Bekbauly checks the comparison, evidence boundary and proposed backend/data decisions.
- [ ] Dinmukhammed confirms or requests changes to Flutter and HTTP/JSON interaction decisions; record actual agreement, not inferred approval from past commits.
- [ ] Both review the shared PostgreSQL/scheduling decisions and record unresolved operational risks.
- [ ] Link this deliverable/PR to #11 and complete peer review before marking Done. Deployment, extended data collection, #10/#12 updates and ML experiments are separate gates, not prerequisites for comparing the alternatives.

### Additional official references (checked 2 December 2026)

The October references remain the basis for framework alternatives. The additional official documentation below supports the new deployment and evaluation discussion, not project-specific performance claims.

- [U1 — PostgreSQL 16: SQL dump and restore](https://www.postgresql.org/docs/16/backup-dump.html).
- [U2 — Neon: connection pooling](https://neon.com/docs/connect/connection-pooling).
- [U3 — GitHub Actions: workflow events including schedule and workflow_dispatch](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows).
- [U4 — scikit-learn: common pitfalls and leakage prevention](https://scikit-learn.org/stable/common_pitfalls.html).
- [U5 — Flutter: networking](https://docs.flutter.dev/data-and-backend/networking).
