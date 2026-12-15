# Airfare Monitoring KZ: Project Charter

**Development of a Mobile Application for Monitoring and Analyzing Airfare Dynamics on Domestic Routes in Kazakhstan**

Astana IT University (AITU), BSc Software Engineering capstone. Team: Dinmukhammed (@Swoksaar0) and Bekbauly (@Bekbauly). Supervisor: Senior Lecturer Arailym Zhanbolatkyzy Orazova. Competition track: Track B, Engineering Governance and Zero-Defect Challenge (CLO1 and CLO3).

This version reflects the repository on 2026-12-15 (updated under issue [#8](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/8) after PRs [#32](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/32) and [#36](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/36)). Both students approved the charter and MVP scope in PR #32; traveler interviews ([#2](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/2)) and supervisor feedback ([#15](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/15)) remain open, so issues [#1](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/1) and [#4](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/4) stay open.

## Problem statement

Travelers who follow fares on domestic routes usually compare prices from different days by memory or by screenshots. When an Almaty–Astana quote looks cheaper than yesterday's, it is often unclear whether the price really fell, whether the quote is for a different departure date, or whether the site simply showed a cached offer.

We want to find out whether a price history for one direction and one departure date, together with a clear freshness label and a price alert, helps travelers decide when to check again. Until we have spoken to 3–5 travelers (issue [#2](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/2)), we treat this need as a hypothesis.

## Stakeholders

| Stakeholder | Role and interest | Influence | Engagement |
| --- | --- | --- | --- |
| Senior Lecturer Arailym Zhanbolatkyzy Orazova | Supervisor and instructor; reviews scope, methods and results | High | Checkpoint reviews and demos; feedback is logged in issue [#15](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/15). |
| Dinmukhammed (@Swoksaar0) | User research, Flutter client, UX and cloud setup | High | Daily board updates; keeps scope/board current, runs demos and reviews backend pull requests. |
| Bekbauly (@Bekbauly) | FastAPI backend, data quality, fare providers and evaluation | High | Daily board updates; maintains tests, audits data and reviews client pull requests. |
| Domestic travelers | Potential users who need a price history for one trip that they can trust | Medium | 3–5 consented interviews and prototype walkthroughs, including how they read a cached quote. |
| Travelpayouts and SerpApi | Fare data providers; their coverage, timestamps and quotas limit what the app can show | High | We monitor quotas and always keep the source of every quote, even when fields are missing. |
| Peer reviewers and defense panel | Assess individual contributions and repository discipline | High | Follow the [task board](https://github.com/users/Swoksaar0/projects/2/views/1), inspect live demos, traceable PRs and rerunnable tests. |

## Objectives

- **Academic.** Agree on a release scope with measurable criteria (CLO1) and show each student's contribution through issues, reviewed changes, repeatable tests and a fixed starting point (CLO3).
- **Product.** Release an Android app in which a user picks a domestic route and departure date, sees the observed one-way prices in KZT over time, compares the latest verified quote with the earlier median, and receives a single push notification when the price reaches their threshold.

## Scope

**In scope:** Flutter app for Android; FastAPI backend; the 12 seeded directions (one direction and one departure date at a time); controlled price collection from two providers; PostgreSQL storage; history per route and date; freshness labels; the earlier median; alert rules with push delivery without duplicates. Favorite routes are optional. A dataset audit and a price model are added only if we collect enough independent history.

**Out of scope:** booking and payments, a native iOS release, complete airline, fare-class or baggage coverage, real-time guarantees, "best day to buy" advice and any prediction shown in the app without validation. The reasons are explained in the [MVP](MVP.md).

## Success criteria

Each criterion has a concrete test. When we run it, we record the date, inputs, expected and actual result, the commit and the reviewer. The 120-second delivery window in SC-6 is our proposal and still needs to be agreed.

| ID | How we test it | Status on 2026-12-15 |
| --- | --- | --- |
| SC-1 | Both students approve the same revision of the charter and MVP, 3–5 anonymized interviews are linked to scope decisions, and the supervisor's decision is recorded. No scope questions are left open. | Partly met: Bekbauly approved the charter and MVP written by Dinmukhammed in [PR #32](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/32), so both of us signed the same revision. Interviews ([#2](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/2)) and supervisor feedback ([#15](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/15)) are still open, so #1 and #4 stay open. |
| SC-2 | Each student edits board cards and authors at least one merged pull request approved by the other. Every newly closed issue traces to an approved pull request and a commit on main, with no direct pushes and no WIP-limit breaches. | Met so far: `main` is protected by [ruleset 29357198](https://github.com/Swoksaar0/airfare-monitoring-kz/rules/29357198) (1 required approval, stale approval dismissal, conversation resolution, no force pushes or deletion), `.github/pull_request_template.md` is tracked, and each student has mutually approved merged PRs ([PR #32](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/32) by Dinmukhammed, [PR #36](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/36) by Bekbauly). Issue [#8](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/8) closes through this workflow. |
| SC-3 | Seeding an empty database twice adds 12 routes, then none. A dated Neon export matches the counts in the [prior-work snapshot](PRIOR_WORK.md) with zero demo rows. Scheduled runs 1–48 all finish successfully. | Mostly met: the seed test passed, all 48 collection runs finished successfully on GitHub, and the dated Neon extract in [neon-production-snapshot-2026-12-12.json](evidence/neon-production-snapshot-2026-12-12.json) shows 15,695 real rows and no demo rows. In the database 39 of these runs are recorded as completed and 9 as partial (morning SerpApi slots with unpriced results); none failed. |
| SC-4 | On commit `993303b`, 68/68 backend tests, 16/16 offline checks without provider calls and 7/7 dispatch tests pass. Later changes go through the review checklist in the [MVP](MVP.md). | Met locally (logs in package `verification/`); [PR #30](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/30) also reports the first two suites. |
| SC-5 | The app reproduces the three [test fixture](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/backend/tests/fixtures/issue21_mobile_contract.json) cases exactly, and on Android two future dates on one live route match the API with no dates mixed up. | Partly met: [PR #19](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/19) (linked to [#6](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/6)) passes 17/17 Flutter tests and builds for the Web. Live Android integration against the API is tracked in issue [#33](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/33) (due 26 Dec). |
| SC-6 | A fresh, verified fare equal to the threshold of a new active rule produces one send and one device receipt within 120 seconds. The negative cases in MVP-6 produce nothing. | Open: the backend records one state update and none on replay; server-side deactivation and device delivery are tracked in issue [#34](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/34) (due 10 Jan). |
| SC-7 | We apply the data thresholds below. A model can appear in the app only if its mean absolute error is lower than both baselines on the same test cases. | Open: [PR #31](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/31) (linked to [#35](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/35)) is in `Review / QA`; the experiment itself is tracked in issue [#35](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/35) (due 20 Jan). |

**Track B audit.** From commit `993303b` onwards we check two rates: that every newly closed issue has a complete chain of criterion, approved pull request, `Review / QA` pass, commit on `main` and QA record, and that every update to `main` came through an approved, issue-linked pull request. Both have to reach 100%. Each student works on one task at a time (`In Progress` WIP limit: 2 total, 1 per student) and reviews one item at a time. The branch rules, PR template, activity log and peer audit are tracked under issues [#8](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/8) and [#16](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/16).

**Price model.** Following the [verification plan](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/docs/VERIFICATION_PLAN.md), we train a model only with at least 30 days of collection, at least 100 independent labeled pairs and at least 10 cases per reported group in the validation and test sets. The data is split by UTC day in time order (60/20/20), without demo rows, repeated observations or pairs that cross a cutoff. We report N, coverage, MAE and RMSE in KZT. If the data falls short, we publish the counts and keep descriptive results only; if the model does not beat both the last observed price and the earlier median, it stays out of the app.
