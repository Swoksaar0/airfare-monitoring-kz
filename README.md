# Airfare Monitoring KZ

Development of a mobile application for monitoring and analyzing airfare dynamics on selected domestic routes in Kazakhstan.

## Diploma topic

- **English:** Development of a Mobile Application for Monitoring and Analyzing Airfare Dynamics on Domestic Routes in Kazakhstan.
- **Русский:** Разработка мобильного приложения для мониторинга и анализа динамики цен на авиабилеты по внутренним маршрутам Казахстана.
- **Қазақша:** Қазақстанның ішкі әуе бағыттары бойынша авиабилеттер бағасының динамикасын бақылауға және талдауға арналған мобильді қосымшаны әзірлеу.

## Problem, users and expected outcomes

Travelers planning domestic flights need a way to inspect historical airfare observations, distinguish recent quotes from stale or unknown data, and track a price threshold. The project investigates whether repeated price observations and statistical analysis can support those decisions. The usefulness of these features still requires real user feedback; see [user discussions](docs/USER_DISCUSSIONS.md) and [existing systems](docs/EXISTING_SYSTEMS.md).

The expected outcomes are a mobile client, backend API, documented database, provenance-aware observation dataset, historical price visualization, threshold notifications and a reproducible evaluation report. A trained, validated real-world prediction model and confirmed push delivery are not established by the current implementation.

## Team

| Member | Responsibilities |
| --- | --- |
| [Bekbauly](https://github.com/Bekbauly) | Data sources, backend API, database, collection, statistical analysis and ML experiments |
| [Dinmukhammed](https://github.com/Swoksaar0) | User research, requirements, Flutter client, UX, visualization and notification functionality |

Both students contribute to architecture, integration, verification, documentation and peer review.

**Academic supervisor:** Senior Lecturer Arailym Zhanbolatkyzy Orazova.

## Scope

The first version monitors one-way airfare quotes in KZT for selected directional domestic routes. History is scoped to a route and departure date. Unknown source timestamps, provider failures and cached quotes must be represented explicitly. Android is the initial mobile target; a Flutter Web demo is also available. Booking, payment, guaranteed inventory coverage and guaranteed purchase recommendations are outside scope.

| Origin | Destinations |
| --- | --- |
| ALA (Almaty) | NQZ, CIT, SCO, GUW, AKX, KGF |
| NQZ (Astana) | ALA, CIT, SCO, GUW, AKX, UKK |

These 12 seed directions are not a guarantee of available live fares for every departure date.

## Implementation status — 3 December 2026

This README describes the local integrated development snapshot at `61e857b` (before this documentation change). **Not all of its code is merged into GitHub main.**

| Revision or branch | Contents | Status at this checkpoint |
| --- | --- | --- |
| [`main` at `199914d`](https://github.com/Swoksaar0/airfare-monitoring-kz/commit/199914d) | Shared backend, verification and checkpoint documents | Published baseline |
| [PR #30](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/30) | Provider validation, cache identity, analytics and collection error handling | Published, review pending |
| [`perf/collector-memory-optimization`](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/perf/collector-memory-optimization) | Scoped collector history loading | Published branch, not merged |
| [PR #31](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/31) | Read-only data-quality audit | Published, review pending |
| [`feat/dataset-export`](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/feat/dataset-export) | Reproducible CSV export | Published branch, not merged |
| `308eb0c`, `61e857b` | Feature engineering and four-model evaluation | Local commits on `local/full-integration`, not published at checkpoint |
| [Flutter PR #19](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/19) | Mobile demo and experimental HTTP integration | Separate client branch; end-to-end integration not established here |

The published backend supports authenticated collection, provider failure handling without fabricated market prices, exact money values, observation deduplication, route/date history, statistical assessment and alert-rule state updates. Collection scheduling is defined in GitHub Actions. The existence of these mechanisms does not establish uninterrupted production operation or actual push delivery. Neon deployment and mobile integration require separate verification.

## Architecture

```mermaid
flowchart LR
    Client[Flutter client] -.->|HTTP integration| API[FastAPI]
    Scheduler[GitHub Actions / operator CLI] --> Collector[Collector]
    API --> Collector
    Collector --> TP[Travelpayouts]
    Collector --> SP[SerpApi Google Flights]
    Collector --> DB[(PostgreSQL)]
    API --> DB
    API --> Stats[Statistical analytics]
    Stats --> DB
    DB -.->|isolated restored database| Audit[Read-only audit]
    Audit --> Export[CSV export]
    Export --> Features[Temporal feature engineering]
    Features --> Eval[Offline ML evaluation]
```

The ML path is offline and is not wired into the live prediction endpoint. Threshold state changes are not proof of delivered notifications. See [architecture](docs/ARCHITECTURE.md), [context diagram](docs/diagrams/system-context.svg), [component diagram](docs/diagrams/components.svg), [entity diagram](docs/diagrams/entities.svg), and [data flow](docs/diagrams/data-flow.svg). The existing diagram set is a checkpoint draft and still needs alignment with the December implementation under issue #12.

## Data collection and persistence

- Travelpayouts and SerpApi Google Flights are the implemented external sources. Empty responses, missing credentials and provider failures do not authorize simulated market prices.
- Source time and collection time are distinct; unknown source time remains unknown. Cached data is not guaranteed live inventory. Source freshness is evaluated against a configurable window (default 48 hours).
- The current schema includes `routes`, `price_snapshots`, `collection_runs` and `price_alerts`. Snapshots preserve route/date, exact KZT price, provider, source/collection timestamps, observation identity and cache/demo metadata. Repeated sightings do not automatically constitute independent price changes.
- PostgreSQL migrations are in `backend/migrations/`. Use the documented migration procedure for existing databases; automatic table creation does not migrate an incompatible legacy schema.
- The old SCAT parser is not integrated in this checkout. Its separate documentation and evidence remain issue #10.

See [collection setup](backend/COLLECTION_SETUP.md), [history contract](backend/HISTORY_CONTRACT.md) and [security contract](backend/SECURITY_CONTRACT.md).

## Technologies

| Area | Technology |
| --- | --- |
| Backend | Python, FastAPI, Uvicorn, Pydantic |
| Database | PostgreSQL 16, SQLAlchemy, Psycopg2; Neon-related integration files |
| Provider HTTP | HTTPX, Travelpayouts, SerpApi |
| Analytics | Python statistics; offline scikit-learn 1.8.0 models |
| Mobile | Flutter / Dart, separate `mobile-app` branch |
| Automation and tests | GitHub Actions, unittest, PostgreSQL verification scripts |
| Architecture and documentation | Markdown, PlantUML sources, SVG diagrams |

See [technology comparison](docs/TECHNOLOGY_COMPARISON.md) and [literature review](docs/LITERATURE_REVIEW.md).

## Repository structure

```text
airfare-monitoring-kz/
  .github/workflows/       Backend CI and collection schedule
  backend/
    .env.example          Configuration template (no live credentials)
    docker-compose.yml    Local PostgreSQL configuration
    requirements.txt      Backend dependencies
    requirements-ml.txt   Optional ML dependencies (local ML snapshot)
    app/                  API, configuration, models, CLI and services
      services/providers/ Provider adapters and response validation
    migrations/           SQL integrity migrations
    tests/                Regression and PostgreSQL verification tests
    tools/                Audit, export, features and evaluation tools
  docs/
    diagrams/             Editable PlantUML, SVG exports and renderer
    evidence/             Verification scripts and historical reports
    prototype/            Earlier browser UI reference
    *.md                  Requirements, architecture, research and plans
  functions/              TypeScript dispatch implementation and tests
  neon.ts                 Neon-related integration entry point
  package.json            TypeScript/JavaScript project configuration
  README.md
```

The `mobile/` source is in the [mobile-app branch](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/mobile-app/mobile), not this checkout. Audit/export and ML files are available only on the revisions listed above until merged. Generated datasets, database dumps, local secrets and virtual environments must stay outside commits.

## Local setup

Use Python 3.12 (the backend CI version), Git and Docker Compose. The commands below are for a **new disposable development database**, not an existing legacy collector database. Check port 5433 and container names before starting Docker; do not replace an existing database or remove its volumes.

From the repository root, in PowerShell:

```powershell
cd backend
py -3.12 -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
# Review .env; configure a dedicated database and a private operator key.
docker compose up -d
docker compose exec postgres pg_isready -U kz_user -d kz_flights
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

On Linux/macOS use `python3.12 -m venv .venv`, `.venv/bin/python` and `cp .env.example .env` only if `.env` is absent. The backend dependencies use version ranges; the optional ML dependency pins scikit-learn but does not lock all transitive packages.

`DATABASE_URL` identifies the local database; `DATABASE_URL_UNPOOLED` is optional for deployments requiring a direct connection. `TRAVELPAYOUTS_TOKEN`, `SERPAPI_KEY` and `COLLECT_API_KEY` must be configured privately where needed. Empty provider credentials do not generate market observations. See the collection/security contracts for budgets and operator authentication. Do not commit `.env`, access keys, device tokens or raw confidential data.

Read-only smoke checks in a second terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/routes
```

Interactive API documentation: [Swagger UI](http://127.0.0.1:8000/docs) and [OpenAPI](http://127.0.0.1:8000/openapi.json). See the [Flutter launch instructions](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/mobile-app/mobile/README.md) for client demo mode, which is distinct from live collection.

## API overview

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Service health/version |
| GET | `/api/v1/routes` | Active directions |
| POST | `/api/v1/collect` | Authorized, budget-controlled collection |
| GET | `/api/v1/collection-runs` | Recent collection outcomes |
| GET | `/api/v1/routes/{route_id}/history?departure_date=YYYY-MM-DD` | Route/date history; optional `only_fresh` |
| GET | `/api/v1/routes/{route_id}/analytics?departure_date=YYYY-MM-DD` | Statistical assessment |
| POST | `/api/v1/alerts` | Create threshold tracking rule |

The CLI supports `python -m app.cli plan`, `collect`, `daemon` and `status` from `backend/`. Use `--help` and the collection setup guide before invoking a collection command that consumes provider quota or writes observations.

## Verification

From `backend/`, in a separate test terminal with an installed virtual environment:

```powershell
$py = '.\.venv\Scripts\python.exe'
$env:DATABASE_URL = 'sqlite:///:memory:'
$env:DATABASE_URL_UNPOOLED = ''
$env:TRAVELPAYOUTS_TOKEN = ''
$env:SERPAPI_KEY = ''
# Install the following only on a revision containing requirements-ml.txt.
& $py -m pip install -r requirements-ml.txt
& $py -m unittest discover -s tests -v
```

For the baseline without ML files, omit the optional ML install. The standard backend CI installs `requirements.txt`; full ML evaluation requires the optional dependency set. The following results are checkpoint observations, not a claim of production performance:

| Check | Result |
| --- | --- |
| Baseline regression suite | 56 tests |
| Integrated local backend at `61e857b` | 110/110 tests passed on 3 December (14.596 s, Windows) |
| PostgreSQL export from restored 2 December backup | 1,259 observations; 2,004 daily checks; all three CSV SHA-256 checks passed |
| Verified candidates in that backup | 0; real model training blocked |
| Synthetic ML end-to-end | Four models evaluated; Linear Regression selected by validation MAE |

Historical published evidence: [verification results](docs/VERIFICATION_RESULTS.md), [verification plan](docs/VERIFICATION_PLAN.md) and [evidence directory](docs/evidence/). December local ML and export terminal results are not yet published evidence files; attach reviewed, sanitized reports before submission. Historical October findings are not current defect assertions.

## Offline dataset and ML workflow

Only run audit/export against a dedicated restored PostgreSQL database on `127.0.0.1` named `airfare_quality_audit_<digits>`. These tools use read-only transactions. Do not point them at production or Neon. Run from `backend/`, on the integrated revision, with a privately configured `AIRFARE_AUDIT_DATABASE_URL` and new output paths outside the repository. The commands assume the restored database is already accessible from the executing process.

```powershell
$py = '.\.venv\Scripts\python.exe'
$root = Join-Path $env:TEMP ('airfare-' + (Get-Date -Format yyyyMMddHHmmss))
New-Item -ItemType Directory -Path $root | Out-Null
& $py tools/data_quality_audit.py --output "$root/audit.json"
& $py tools/dataset_export.py --dataset-id restored-backup --output-dir "$root/export"
& $py tools/ml_features.py --input-dir "$root/export" --output-dir "$root/features"
& $py tools/ml_evaluate.py --input-dir "$root/features" --output-dir "$root/evaluation"
& $py tools/ml_evaluate.py --synthetic-demo --output-dir "$root/synthetic"
```

Check exit status after each command before continuing. The export creates `observations.csv`, `verified_observations.csv`, `daily_history.csv` and a manifest with SHA-256 hashes. Feature engineering creates chronological train/validation/test splits (approximately 60/20/20 by UTC collection day), excludes boundary-crossing targets and uses only information available at the feature timestamp. The target is the next observed offer in the same route/date/provider/transfers series, not a fixed-horizon or same-ticket forecast. Models: last price, historical median, linear regression and random forest. Selection uses validation MAE; final test evaluation is separate. The provisional readiness gate is 30 collection days and 100 retained pairs; it is not evidence of representativeness.

The synthetic experiment (80 train, 24 validation, 28 test examples) selected Linear Regression: test MAE 585.11 KZT, RMSE 819.75 KZT, MAPE 1.57%. **These values are synthetic experiment results only.** The restored real dataset returned `insufficient_data`; no real predictive accuracy or deployment is claimed.

## Documentation and collaboration

- [Documentation index](docs/README.md), [proposal](docs/PROJECT_PROPOSAL.md), [requirements](docs/REQUIREMENTS.md), [project plan and risks](docs/PROJECT_PLAN.md).
- [Diagram sources and exports](docs/diagrams/), [browser prototype](docs/prototype/README.md), [Flutter prototype](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/mobile-app/mobile).
- [GitHub Projects board](https://github.com/users/Swoksaar0/projects/2/views/1), [issues](https://github.com/Swoksaar0/airfare-monitoring-kz/issues), [branch workflow](docs/BRANCH_WORKFLOW.md).
- [Supervisor feedback record](docs/SUPERVISOR_FEEDBACK.md).

Remaining work includes architecture alignment (#12), separate SCAT parser documentation (#10), actual supervisor feedback (#15), reviewed submission (#16), integration and real user/notification verification. README task [#9](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/9) requires a deliverable link, access verification as needed and teammate review before closure. No release tag is claimed here.

Use scoped branches and reviewed PRs. Do not push the combined local integration branch directly into main. Keep secrets, database backups and confidential datasets outside Git, and verify staged files before publishing. A real-model evaluation is possible only after suitable distinct observations accumulate; the current ML pipeline is experimental.
