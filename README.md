# Airfare Monitoring KZ

Development of a mobile application for monitoring and analyzing airfare dynamics on selected domestic routes in Kazakhstan.

## Diploma topic

- **English:** Development of a Mobile Application for Monitoring and Analyzing Airfare Dynamics on Domestic Routes in Kazakhstan.
- **Русский:** Разработка мобильного приложения для мониторинга и анализа динамики цен на авиабилеты по внутренним маршрутам Казахстана.
- **Қазақша:** Қазақстанның ішкі әуе бағыттары бойынша авиабилеттер бағасының динамикасын бақылауға және талдауға арналған мобильді қосымшаны әзірлеу.

**Current stage (12 December 2026):** Backend API, PostgreSQL schema and integrity migrations (`001`, `002`), automated 4x/day cloud collection (`Neon Cron → Neon Function → GitHub Actions`), and `Backend CI` are operational on `main` ([`993303b`](https://github.com/Swoksaar0/airfare-monitoring-kz/commit/993303b28684694a8130f914e12448f02e234cf2)). The Flutter/Dart Web demo client is maintained on `mobile-app` in open Draft [PR #19](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/19). Live Android integration, FCM device delivery, user interviews ([#2](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/2)), supervisor feedback ([#15](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/15)), and validated ML forecasting remain open.

## Track B Governance & Project Links

- [Project Charter](docs/CHARTER.md) — scope boundaries, stakeholders, success criteria (`SC-1`..`SC-7`), and Track B audit rules ([#1](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/1), [#4](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/4))
- [Agreed MVP](docs/MVP.md) — Must Have / Should Have / Won't Have table, acceptance checks (`MVP-1`..`MVP-8`), and peer review gate ([#1](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/1), [#4](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/4))
- [Prior-Work Snapshot](docs/PRIOR_WORK.md) — baseline `993303b`, verified suites, issue-to-PR lineage, and open risks ([#9](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/9), [#16](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/16))
- [Redacted Neon Production Snapshot (2026-12-12)](docs/evidence/neon-production-snapshot-2026-12-12.json) — dated provider counts (`15,695` real rows, `0` demo rows), run summary, and verified `CHECK` constraints
- [Pull Request Template](.github/pull_request_template.md) — required QA, rollback, and peer approval checklist ([#8](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/8))
- [Documentation Index](docs/README.md) — full research, requirements, architecture, diagrams, and verification records
- [Backend Collection Setup](backend/COLLECTION_SETUP.md) · [History Contract](backend/HISTORY_CONTRACT.md) · [Security Contract](backend/SECURITY_CONTRACT.md)
- [GitHub Repository](https://github.com/Swoksaar0/airfare-monitoring-kz) · [GitHub Projects Board](https://github.com/users/Swoksaar0/projects/2/views/1) · [All Issues](https://github.com/Swoksaar0/airfare-monitoring-kz/issues)
- [Primary Flutter/Dart Prototype (`mobile-app`)](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/mobile-app/mobile/README.md) — Draft [PR #19](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/19) ([#6](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/6)) · [Earlier browser sketch](docs/prototype/README.md)

## Branches and ownership

| Branch | Purpose | Main owner |
| --- | --- | --- |
| [main](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/main) | Shared integration base; changes arrive through reviewed PRs | Both students |
| [mobile-app](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/mobile-app) | Flutter client, 17 unit/widget tests, and Web demo under `mobile/` (open [PR #19](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/19)) | Dinmukhammed (`@Swoksaar0`) |
| [feat/data-quality-audit](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/feat/data-quality-audit) | Dataset audit and ML preparation experiment (open [PR #31](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/31)) | Bekbauly (`@Bekbauly`) |
| [pre-defense-documents](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/pre-defense-documents) | Preserved checkpoint documentation branch | Both students |

See [branch workflow](docs/BRANCH_WORKFLOW.md). Historical baseline tag: `prob-period-1` at [`eff0844`](https://github.com/Swoksaar0/airfare-monitoring-kz/commit/eff08449f4a8d4739f87c363d00b28c5dcc3e3ff).

## Problem, target users, and relevance

The project investigates how repeated observations of domestic airfare quotes for a specific direction and departure date can help travelers distinguish cached or outdated quotes from current observations and evaluate prices against historical norms.

The intended users are domestic travelers in Kazakhstan planning flights across selected routes who want to review route/date history, see explicit quote freshness and source timestamps, and set price thresholds for alerts. This utility hypothesis remains pending validation through 3–5 consented user interviews in [#2](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/2). See also the [literature review](docs/LITERATURE_REVIEW.md), [backend literature addendum](docs/LITERATURE_BACKEND_REVIEW.md), and [existing systems comparison](docs/EXISTING_SYSTEMS.md).

## Aim and objectives

**Aim:** develop and evaluate a mobile application supported by an automated data-collection backend that stores domestic airfare observations with explicit provenance and presents their dynamics to travelers.

Objectives:

1. Validate user needs through 3–5 interviews and finalize testable scope/requirements ([#1](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/1), [#2](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/2), [#4](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/4)).
2. Collect and maintain repeated one-way KZT observations across 12 domestic routes with explicit departure date, provider, UTC source/collection timestamps, and deduplication keys.
3. Expose validated REST API endpoints for routes, collection runs, deduplicated route/date history, statistical assessment, and alert tracking rules.
4. Integrate the Flutter client with the live API, server-backed rule management, and verifiable FCM delivery.
5. Evaluate statistical and machine learning models against prior-only median and persistence baselines using chronological validation on sufficient independent history.

## Team and responsibilities

| Team member | GitHub account | Main responsibilities |
| --- | --- | --- |
| Bekbauly | [@Bekbauly](https://github.com/Bekbauly) | Data sources, backend API, PostgreSQL schema/migrations, collector quality & security fixes, statistical analysis, and ML experiments |
| Dinmukhammed | [@Swoksaar0](https://github.com/Swoksaar0) | User research, requirements, mobile UX/UI, Flutter client, cloud scheduling (`Neon Cron` + `Neon Function`), GitHub governance, and notifications |

Both students perform independent peer review across backend, cloud, mobile, and documentation PRs.

**Academic supervisor:** Senior Lecturer Arailym Zhanbolatkyzy Orazova.

## Scope summary

### Included in v1 (see [MVP](docs/MVP.md))

- 12 seeded **directional** domestic routes (`A → B` and `B → A` tracked separately); one-way quotes in `KZT`.
- Explicit provenance (`provider`, `is_demo`, `is_cached`, `is_fresh`, nullable `source_found_at`, `observation_key`).
- Prior-only historical median baseline and protected linear trend fallback (predictions excluded from UI unless chronological test MAE beats baselines).
- Android mobile client (Flutter/Dart), server-backed alert rules, and duplicate-safe FCM delivery.

### Excluded from v1

Ticket booking, checkout/payments, exhaustive fare/baggage inventory, real-time seat availability guarantees, native iOS release, and unvalidated "best day to buy" guarantees.

## Implementation status (12 December 2026)

| Component | Status | Evidence or open boundary |
| --- | --- | --- |
| Backend API & models | Operational on `main` | FastAPI + SQLAlchemy (`Route`, `CollectionRun`, `PriceSnapshot`, `PriceAlert`), `Numeric(12,2)` money fields ([`main.py`](backend/app/main.py), [`models.py`](backend/app/models.py)) |
| Integrity migrations (`001`, `002`) | Applied & verified on Neon `production` | Monetary precision + 4 `CHECK` constraints verified in [`pg_constraint`](docs/evidence/neon-production-snapshot-2026-12-12.json) |
| Data collection & deduplication | Operational | Travelpayouts v3 (30-day/monthly cache) + SerpApi Google Flights (4 anchor routes × 2 dates), strict date/month/airport/transfers validation, `observation_key` deduplication, zero silent fake prices |
| Automated cloud scheduler | Operational 4x/day | `Neon Cron` (`23 4,10,16,22 * * *` UTC) → `Neon Function` (`airfarecron`) → GitHub Actions `workflow_dispatch`; `7/7` dispatch tests pass ([`dispatch.test.ts`](functions/dispatch.test.ts)) |
| Production database evidence | Verified (`2026-12-12T09:32:34Z`) | Redacted Neon snapshot: `15,695` real rows (`15,583` Travelpayouts + `112` SerpApi), `0` demo rows; `48` runs (`39` completed, `9` partial on morning SerpApi slots, `0` failed) |
| API security & validation | Implemented (#22, PR #26) | `X-Collect-Token` / `Bearer` token auth on `POST /api/v1/collect`, secret redaction, strict Pydantic/404/422 validation, SQL transaction rollback |
| Backend CI & regression tests | Operational & passing | `68/68` unit/integration tests, `16/16` offline checks (`74.34 ms` local SQLite/ASGI P95), GitHub Actions [Backend CI](.github/workflows/backend_ci.yml) active on PR/push |
| Mobile application | Draft Web demo (PR #19) | `17/17` Flutter tests + Web release build pass in `mobile-app`; live API integration (`provider` field alignment) and Android build remain open |
| Alert delivery (FCM) | Partial | Server rule persistence and state updates pass VT-09a; server deactivation endpoint and live Android FCM device receipts remain open |
| Track B governance & research | In progress | `CHARTER.md`, `MVP.md`, `PRIOR_WORK.md`, `.github/pull_request_template.md`, and Neon snapshot added in Track B PR; Ruleset, 5-column board (`#8`), mutual sign-off (`#1`, `#4`), interviews (`#2`), supervisor review (`#15`), and dataset/ML audit ([PR #31](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/31)) remain open |

## Resolved backend defects vs. open boundaries

### Resolved in `#20`–`#22` and post-audit `PR #30`

1. **No silent simulation fallback:** missing tokens or provider failures no longer generate synthetic quotes; explicit error states and `CollectionRun` counters are recorded.
2. **Timestamp, UTC, and cache provenance:** `source_found_at` uses UTC-normalized provider timestamps (`search_metadata.created_at` for SerpApi) and remains `null` when unavailable; cached vs. live semantics and consecutive unchanging cache observations (`observations.py`) are preserved.
3. **Strict provider response validation:** departure dates, target months, airport codes, and integer transfer counts (`validate_transfers`) are validated before saving.
4. **Monetary precision & analytics guards:** prices and thresholds use `Decimal` / `Numeric(12,2)` with DB `CHECK` constraints; `get_route_analytics` excludes the current quote from the prior median and falls back cleanly when regression produces out-of-range outputs.
5. **Operator authorization & exit codes:** `POST /api/v1/collect` requires `COLLECT_API_KEY`; CLI `collect` returns exit code `1` on `failed` runs.

### Remaining open items

- **Morning SerpApi `partial` runs:** since `PR #30`, morning `09:23 Asia/Almaty` runs save all 8/8 anchor quotes while counting unpriced Google Flights `other_flights` itineraries in `error_count` (hence `9` `partial` runs in [neon-production-snapshot-2026-12-12.json](docs/evidence/neon-production-snapshot-2026-12-12.json)).
- **Mobile integration & contract alignment:** Flutter `mobile-app` still uses `DEMO_MODE=true` by default and needs alignment to `provider` (replacing `source`) and live `departure_date` queries.
- **FCM delivery & rule deactivation:** live push delivery receipts (`MVP-6` / `SC-6`) and server-side rule deactivation (`MVP-5`) remain to be implemented and measured.
- **Governance, interviews & ML evaluation:** Branch protection ruleset, 5-column GitHub Projects workflow (`#8`), mutual scope sign-off (`#1`, `#4`), user interviews (`#2`), supervisor comments (`#15`), and chronological ML validation (`PR #31` / `SC-7`) remain open.

## Initial seeded route list

| Origin | Destination | Direction |
| --- | --- | --- |
| ALA | NQZ | Almaty → Astana |
| NQZ | ALA | Astana → Almaty |
| ALA | CIT | Almaty → Shymkent |
| ALA | SCO | Almaty → Aktau |
| ALA | GUW | Almaty → Atyrau |
| ALA | AKX | Almaty → Aktobe |
| NQZ | CIT | Astana → Shymkent |
| NQZ | SCO | Astana → Aktau |
| NQZ | GUW | Astana → Atyrau |
| NQZ | AKX | Astana → Aktobe |
| NQZ | UKK | Astana → Oskemen |
| ALA | KGF | Almaty → Karaganda |

## Architecture and data flow

```mermaid
flowchart TB
    Cron["Neon Cron Trigger (collect-schedule, 4x/day UTC)"] --> Fn["Neon Function (airfarecron / functions/dispatch.ts)"]
    Fn -->|"workflow_dispatch"| GHA["GitHub Actions (collect_prices.yml)"]
    GHA -->|"python -m app.cli collect --mode hybrid"| Collector["Collector & Validators"]
    Collector -->|"Tier 1 (12 routes)"| TP["Travelpayouts Data API v3"]
    Collector -->|"Tier 2 (4 anchor routes)"| Serp["SerpApi Google Flights"]
    Collector --> DB[("Neon PostgreSQL (routes, collection_runs, price_snapshots, price_alerts)")]
    API["FastAPI Service (backend/app/main.py)"] --> DB
    API --> Analytics["Prior-only Median & Protected Linear Assessment"]
    Mobile["Flutter Client (mobile-app PR #19)"] -.->|"Demo fixtures / Experimental HTTP"| API
```

See [architecture diagrams](docs/ARCHITECTURE.md) for historical October snapshots and target-state diagrams.

## Database entities

| Table | Main fields and purpose |
| --- | --- |
| `routes` | Origin/destination IATA codes, city names, `is_active`; unique `(origin_iata, destination_iata)` |
| `collection_runs` | Trigger mode, provider, status (`running`, `completed`, `partial`, `failed`), request/snapshot/duplicate/empty/error/alert counts, `details_json` |
| `price_snapshots` | Route, `departure_date`, `price_kzt` (`Numeric(12,2)`), `currency` (`KZT`), carrier/flight/transfers, `provider`, `source_found_at`, `collected_at`, `last_seen_at`, `seen_count`, `is_fresh`, `is_cached`, `is_demo`, `observation_key`, `collection_run_id` |
| `price_alerts` | `device_token`, `route_id`, `departure_date`, `threshold_kzt` (`Numeric(12,2)`), `is_active`, `last_notified_price_kzt`, `last_notified_at` |

## Repository structure (`main`)

```text
airfare-monitoring-kz/
├── .github/
│   ├── pull_request_template.md
│   └── workflows/
│       ├── backend_ci.yml
│       └── collect_prices.yml
├── .gitignore
├── README.md
├── package.json
├── neon.ts
├── functions/
│   ├── dispatch.ts
│   └── dispatch.test.ts
├── backend/
│   ├── .env.example
│   ├── COLLECTION_SETUP.md
│   ├── HISTORY_CONTRACT.md
│   ├── SECURITY_CONTRACT.md
│   ├── docker-compose.yml
│   ├── requirements.txt
│   ├── migrations/
│   │   ├── 001_issue20_price_integrity.sql
│   │   └── 002_issue20_alert_integrity.sql
│   ├── app/
│   │   ├── main.py
│   │   ├── cli.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── money.py
│   │   ├── schemas.py
│   │   └── services/
│   └── tests/
│       ├── test_alert_money.py
│       ├── test_collector_and_api.py
│       ├── check_issue21_postgres.py
│       ├── check_issue22_postgres.py
│       └── fixtures/issue21_mobile_contract.json
└── docs/
    ├── CHARTER.md
    ├── MVP.md
    ├── PRIOR_WORK.md
    ├── README.md
    ├── evidence/
    │   └── neon-production-snapshot-2026-12-12.json
    └── ...
```

Flutter source, tests, and build instructions reside in the `mobile/` directory on branch [`mobile-app`](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/mobile-app/mobile).

## Running the backend locally

```powershell
git clone https://github.com/Swoksaar0/airfare-monitoring-kz.git
cd airfare-monitoring-kz/backend

py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
# Edit .env locally (never commit .env or real API keys)

docker compose up -d
docker compose exec postgres pg_isready -U kz_user -d kz_flights

.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

See [COLLECTION_SETUP.md](backend/COLLECTION_SETUP.md) for CLI commands (`plan`, `collect`, `daemon`, `status`), Neon Function deployment, and GitHub Actions setup.

## API endpoints (`backend/app/main.py`)

| Method | Endpoint | Behavior |
| --- | --- | --- |
| `GET` | `/health` | Returns `{"status": "ok", "version": ...}` |
| `GET` | `/api/v1/routes` | Returns active seeded routes |
| `POST` | `/api/v1/collect` | Operator-protected (`X-Collect-Token` or `Authorization: Bearer ...`); supports `days_ahead` and `mode` (`single`, `hybrid`, `travelpayouts`, `serpapi`) |
| `GET` | `/api/v1/collection-runs` | Returns recent collection run summaries (`limit` 1–100) |
| `GET` | `/api/v1/routes/{route_id}/history` | Requires `departure_date=YYYY-MM-DD`; filters `is_demo=False`, groups repeated observations (`seen_count`, `last_seen_at`), and optionally filters `only_fresh` |
| `GET` | `/api/v1/routes/{route_id}/analytics` | Requires `departure_date=YYYY-MM-DD`; returns current quote, prior-only median, bounded linear estimate, and assessment |
| `POST` | `/api/v1/alerts` | Validates active route (`404`) and positive numeric threshold (`422`); persists alert rule |

## Verification and testing

Run offline checks from the repository root (`main` baseline `993303b`):

```powershell
# Backend unit and integration suite (68 tests)
cd backend
python -m unittest discover -s tests -v

# Offline diagnostic scenarios (16 checks)
cd ..
python docs/evidence/check_backend_current.py --backend-root backend --source-commit 993303b --output backend-check-report.json

# Neon Function trigger verification tests (7 tests)
npm test
```

Latest verified results on `993303b`:
- **Backend suite:** `68/68 PASS` (`backend/tests`)
- **Offline diagnostics:** `16/16 PASS` (`74.34 ms` local SQLite/ASGI P95, zero live provider calls)
- **Neon Function dispatcher:** `7/7 PASS` (`functions/dispatch.test.ts`)
- **Flutter Web prototype (`mobile-app` at `d14b0d8`):** `17/17 PASS`, static analysis clean, release Web build succeeded

Historical pre-repair diagnostics from 23–24 October 2026 are preserved in [VERIFICATION_RESULTS.md](docs/VERIFICATION_RESULTS.md) and `docs/evidence/backend-results-2026-10-24.json` for audit traceability.
