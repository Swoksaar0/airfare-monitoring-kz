# Airfare Monitoring KZ — Project Charter

**Development of a Mobile Application for Monitoring and Analyzing Airfare Dynamics on Domestic Routes in Kazakhstan**

Astana IT University (AITU), BSc Software Engineering capstone. Track B, Engineering Governance & Zero-Defect Challenge (CLO1 and CLO3). Baseline **2026-12-12**. Scope review is open under [#1](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/1) and [#4](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/4).

## Problem statement

A traveler checking one departure repeatedly can mistake a cached fare or a quote for another date for a price change. We will test whether a history for one direction and one departure date, explicit freshness and a price alert help travelers decide when to check again. The need remains a hypothesis until the interviews in [#2](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/2).

## Stakeholders

The [README](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/README.md) names the students and supervisor. The following influence assessments and engagement actions are proposed.

| Stakeholder | Interest and influence | Engagement |
| --- | --- | --- |
| Senior Lecturer Arailym Zhanbolatkyzy Orazova | Supervisor and instructor, high | Review scope and methods. Log actual feedback in [#15](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/15). |
| Dinmukhammed (@Swoksaar0) | Product, Flutter, research and cloud infrastructure, high | Maintain scope and board, run demos and review backend changes. |
| Bekbauly (@Bekbauly) | FastAPI, data, security and evaluation, high | Publish tests, audit data and review client changes. |
| Domestic travelers | Understand the history of one trip, medium | Conduct 3–5 consented interviews and test how travelers read a cached quote. |
| Travelpayouts and SerpApi | Provider coverage, semantics and quotas, high | Check source behavior, budgets and missing data. |
| Peer reviewers and defense panel | Verifiable work, high | Inspect the [board](https://github.com/users/Swoksaar0/projects/2/views/1), review history and reproduce a check. |

## Objectives

- **Academic.** Define a measurable release scope (CLO1) and prove individual delivery through issues, reviewed changes, reproducible checks and a frozen baseline (CLO3).
- **Product.** Let Android users select a domestic direction and departure date, inspect one-way KZT observations, compare a verified quote with earlier fares and track a threshold.

## Scope

**Included.** Twelve seeded directions, controlled collection, PostgreSQL, route/date history, freshness and uncertainty, prior median, Android integration, rule management and duplicate-safe delivery. Audit the dataset and evaluate candidates when eligible history permits.

**Excluded.** Booking, payments, complete fare or baggage inventory, real-time guarantees, iOS release, “best day to buy” guarantees and unvalidated predictions in the UI. See the [MVP](MVP.md).

## Success criteria

These are proposed acceptance tests. The 120-second device window requires agreement. Save the date, inputs, expected and actual results, revision and reviewer for each test.

| ID | Measurable acceptance condition | Evidence at kickoff |
| --- | --- | --- |
| SC-1 | Obtain two dated approvals of one scope SHA, 3–5 anonymized interviews linked to decisions and one recorded supervisor decision. Leave zero scope decisions unresolved. | [#1](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/1), [#2](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/2), [#4](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/4) and [#15](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/15) remain open. |
| SC-2 | Each student edits a card and authors a merged PR approved by the other. Require 100% in both audits below, zero direct pushes, WIP breaches, bypasses or open findings. | [Main protection](https://api.github.com/repos/Swoksaar0/airfare-monitoring-kz/branches/main) is off. The [baseline tree](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/993303b28684694a8130f914e12448f02e234cf2/.github) lacks a PR template. [#8](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/8) is open. |
| SC-3 | Seed an empty store twice. Expect 12 then 0 additions. Match a dated Neon export to the [snapshot](PRIOR_WORK.md) with zero demo rows. Require 48/48 successful final outcomes for runs 1–48. | VT-01 passed. [48/48 runs](https://github.com/Swoksaar0/airfare-monitoring-kz/actions/workflows/collect_prices.yml) succeeded. Redacted dated Neon extract recorded in [neon-production-snapshot-2026-12-12.json](evidence/neon-production-snapshot-2026-12-12.json) (15,695 real rows, 0 demo rows; 48 runs: 39 completed, 9 partial, 0 failed). |
| SC-4 | At [993303b](https://github.com/Swoksaar0/airfare-monitoring-kz/commit/993303b28684694a8130f914e12448f02e234cf2), pass 68/68 backend tests, 16/16 offline checks with zero provider calls and 7/7 dispatch tests. Apply the [MVP review gate](MVP.md) to changes. | Local reruns passed. [PR #30](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/30) reports the first two suites. See [diagnostics](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/docs/evidence/check_backend_current.py) and [dispatch tests](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/functions/dispatch.test.ts). |
| SC-5 | Match all three [fixture cases](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/backend/tests/fixtures/issue21_mobile_contract.json). On Android, compare two future dates on one live route with the API. Require exact row IDs, prices and medians, with zero mixed dates. | [PR #19](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/19) at [d14b0d8](https://github.com/Swoksaar0/airfare-monitoring-kz/commit/d14b0d8ae006b84e34b33470ba1b168849222057) passed 17/17 Flutter tests. Live Android checks remain open. |
| SC-6 | Use a fresh, verified fare equal to a new active rule’s threshold on the same trip. Require one send and one device receipt within 120 seconds. Run the three negative cases in [MVP-6](MVP.md). | [State update](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/backend/app/services/collector.py) passed VT-09a. Actual device delivery is open. |
| SC-7 | Apply the screening rules below. Publish counts for every failed floor or a comparison on identical test cases. Require lower MAE than both baselines for UI review. | [PR #31](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/31) assesses an older backup. The final audit and model comparison are pending. |

**Track B audit.** From [993303b](https://github.com/Swoksaar0/airfare-monitoring-kz/commit/993303b28684694a8130f914e12448f02e234cf2) exclusive through the candidate, divide complete criterion → Done issue → independently approved PR → reachable SHA → QA chains by all newly Done issues. Count each issue once and reconcile PR cards separately. Divide main updates matched to approved, issue-linked PRs by all main updates. Require 100% for both. Empty sets remain unassessed. Limit active work to one task per student and review to one item per reviewer. Log each move. Retain the rules, template, activity log and signed peer audit under [#8](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/8) and [#16](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/16).

**Evaluation.** Follow the [verification plan](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/docs/VERIFICATION_PLAN.md). Screen for ≥30 collection days, ≥100 independent labeled pairs and ≥10 cases per reported group in each validation and test set. Split UTC days 60/20/20. Exclude demo data, repeated observations and cutoff-crossing pairs. Report N, coverage, MAE and RMSE in KZT. A failed floor requires counts and descriptive results only for the affected scope. Keep predictions out of the UI unless test MAE beats both persistence and the prior-only median on the same cases.
