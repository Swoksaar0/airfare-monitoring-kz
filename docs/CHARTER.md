# Airfare Monitoring KZ: Project Charter

**Development of a Mobile Application for Monitoring and Analyzing Airfare Dynamics on Domestic Routes in Kazakhstan**

Astana IT University (AITU), BSc Software Engineering capstone. Team: Dinmukhammed (@Swoksaar0) and Bekbauly (@Bekbauly). Competition track: Track B, Engineering Governance and Zero-Defect Challenge (CLO1 and CLO3). This version reflects the project on 2026-12-12; the scope is under review in issues [#1](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/1) and [#4](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/4).

## Problem statement

Travelers who follow fares on domestic routes usually compare prices from different days by memory or by screenshots. When an Almaty–Astana quote looks cheaper than yesterday's, it is often unclear whether the price really fell, whether the quote is for a different departure date, or whether the site simply showed a cached offer.

We want to find out whether a price history for one direction and one departure date, together with a clear freshness label and a price alert, helps travelers decide when to check again. Until we have spoken to 3–5 travelers (issue [#2](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/2)), we treat this need as a hypothesis.

## Stakeholders

| Stakeholder | Interest | Influence | Engagement |
| --- | --- | --- | --- |
| Senior Lecturer Arailym Zhanbolatkyzy Orazova | Supervisor and instructor; reviews scope and methods | High | Checkpoint reviews; feedback is logged in issue #15. |
| Dinmukhammed (@Swoksaar0) | Product, Flutter client, user research and cloud setup | High | Keeps the scope and board up to date, runs demos and reviews backend changes. |
| Bekbauly (@Bekbauly) | FastAPI backend, data quality, security and evaluation | High | Maintains the tests, audits the data and reviews client changes. |
| Domestic travelers | A price history for one trip that they can trust | Medium | 3–5 consented interviews, including how they read a cached quote. |
| Travelpayouts and SerpApi | Their coverage, timestamps and quotas limit what we can show | High | We watch quotas and keep the source of every quote, even when fields are missing. |
| Peer reviewers and defense panel | Work that can be checked | High | They can follow the [task board](https://github.com/users/Swoksaar0/projects/2/views/1), review history and rerun a test. |

## Objectives

- **Academic.** Agree on a release scope with measurable criteria (CLO1) and show each student's contribution through issues, reviewed changes, repeatable tests and a fixed starting point (CLO3).
- **Product.** An Android app in which a user picks a domestic route and departure date, sees the observed one-way prices in KZT, compares the latest verified quote with earlier fares and sets a price threshold.

## Scope

**In scope:** the 12 seeded directions, controlled price collection, PostgreSQL storage, history per route and date, freshness labels, the earlier median, Android integration, alert rules and push delivery without duplicates. A dataset audit and a price model are added only if we collect enough independent history.

**Out of scope:** booking and payments, complete fare or baggage coverage, real-time guarantees, an iOS release, "best day to buy" advice and any prediction shown in the app without validation. The reasons are explained in the [MVP](MVP.md).

## Success criteria

Each criterion has a test. When we run it, we record the date, inputs, expected and actual result, the commit and the reviewer. The 120-second delivery window in SC-6 is our proposal and still needs to be agreed.

| ID | How we test it | Status on 2026-12-12 |
| --- | --- | --- |
| SC-1 | Both students approve the same revision of the charter and MVP, 3–5 anonymized interviews are linked to scope decisions, and the supervisor's decision is recorded. No scope questions are left open. | Open: issues #1, #2, #4 and #15 are not signed off yet. |
| SC-2 | Each student edits board cards and authors at least one merged pull request approved by the other. Every newly closed issue traces to an approved pull request and a commit on main, with no direct pushes and no WIP-limit breaches. | Not met yet: main was not protected and there was no PR template (issue [#8](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/8)). |
| SC-3 | Seeding an empty database twice adds 12 routes, then none. A dated Neon export matches the counts in the [prior-work snapshot](PRIOR_WORK.md) with zero demo rows. Scheduled runs 1–48 all finish successfully. | Mostly met: the seed test passed, all 48 collection runs finished successfully on GitHub, and the dated Neon extract in [neon-production-snapshot-2026-12-12.json](evidence/neon-production-snapshot-2026-12-12.json) shows 15,695 real rows and no demo rows. In the database 39 of these runs are recorded as completed and 9 as partial (morning SerpApi slots with unpriced results); none failed. |
| SC-4 | On commit 993303b, 68/68 backend tests, 16/16 offline checks without provider calls and 7/7 dispatch tests pass. Later changes go through the review checklist in the [MVP](MVP.md). | Met locally; [PR #30](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/30) also reports the first two suites. |
| SC-5 | The app reproduces the three [test fixture](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/backend/tests/fixtures/issue21_mobile_contract.json) cases exactly, and on Android two future dates on one live route match the API with no dates mixed up. | Partly met: PR #19 passes 17/17 Flutter tests; the Android check is still open. |
| SC-6 | A fresh, verified fare equal to the threshold of a new active rule produces one send and one device receipt within 120 seconds. The negative cases in MVP-6 produce nothing. | Open: the backend records one state update and none on replay, but delivery to a device is not tested. |
| SC-7 | We apply the data thresholds below. A model can appear in the app only if its mean absolute error is lower than both baselines on the same test cases. | Open: [PR #31](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/31) analyzes an older backup; no model results yet. |

**Track B audit.** From commit 993303b onwards we will check two things: that every newly closed issue has a complete chain of criterion, approved pull request, commit on main and QA record, and that every update to main came through an approved, issue-linked pull request. Both have to reach 100%. Each student works on one task at a time and reviews one item at a time, and every card move is logged. The branch rules, PR template, activity log and our peer audit are kept under issues #8 and #16.

**Price model.** Following the [verification plan](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/docs/VERIFICATION_PLAN.md), we train a model only with at least 30 days of collection, at least 100 independent labeled pairs and at least 10 cases per reported group in the validation and test sets. The data is split by UTC day in time order (60/20/20), without demo rows, repeated observations or pairs that cross a cutoff. We report N, coverage, MAE and RMSE in KZT. If the data falls short, we publish the counts and keep descriptive results only; if the model does not beat both the last observed price and the earlier median, it stays out of the app.
