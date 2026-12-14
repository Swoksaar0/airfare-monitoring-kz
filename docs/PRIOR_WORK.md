# Airfare Monitoring KZ: Prior-Work Snapshot

This file records where the project stood on 2026-12-12, before the Track B iteration at Astana IT University began, so that new work can be told apart from what already existed. Related documents: the [charter](CHARTER.md) and the [agreed MVP](MVP.md). Work is tracked on the [task board](https://github.com/users/Swoksaar0/projects/2/views/1) and in the [issue list](https://github.com/Swoksaar0/airfare-monitoring-kz/issues).

| Reference | State on 2026-12-12 |
| --- | --- |
| Earlier checkpoint | Tag [prob-period-1](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/prob-period-1) at commit eff0844 (`eff08449f4a8d4739f87c363d00b28c5dcc3e3ff`), our previous submission. |
| Iteration baseline | Branch main at commit [993303b](https://github.com/Swoksaar0/airfare-monitoring-kz/commit/993303b28684694a8130f914e12448f02e234cf2) (`993303b28684694a8130f914e12448f02e234cf2`), the merge of PR #30. |
| Mobile client | [PR #19](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/19) (open), branch `mobile-app` at commit d14b0d8. The Flutter code exists only on this branch. |
| Data audit | [PR #31](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/31) (open), branch `feat/data-quality-audit` at commit 6598b0a, not reviewed yet. |

## What already existed

| Area | Work completed before the iteration |
| --- | --- |
| Research and design | A literature review of 14 sources (10 of them scholarly), a backend addendum and a comparison of three existing services on eight criteria. The [documentation index](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/docs/README.md) links the proposal, requirements, architecture, diagrams and review records. |
| Backend | A FastAPI service with history, analytics and alert-creation endpoints, plus written contracts for history and security. PR #24 tested database migrations 001 and 002 on a local PostgreSQL instance. We have applied them in production, and the production extract confirms the resulting money columns and CHECK constraints. |
| Scheduled collection | A Neon Cron trigger calls a small dispatch function, which starts the GitHub Actions collector at 09:23, 15:23, 21:23 and 03:23 (Asia/Almaty time). All 48 runs, from [run 1](https://github.com/Swoksaar0/airfare-monitoring-kz/actions/runs/46319765121) to [run 48](https://github.com/Swoksaar0/airfare-monitoring-kz/actions/runs/48930415410), finished successfully; 33 of them ran on commit 993303b. |
| Tests | Local reruns on commit 993303b passed 68/68 backend tests, 16/16 offline checks and 7/7 dispatch tests. PR #30 reports the first two results as well. The October and early December results in [VERIFICATION_RESULTS.md](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/docs/VERIFICATION_RESULTS.md) predate this baseline. |
| Flutter | A [demo app](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/d14b0d8ae006b84e34b33470ba1b168849222057/mobile/README.md) with date-aware history, local alert rules that persist, and experimental API calls. It passes 17 tests, static analysis and a release Web build. Live Android integration and push delivery are still open. |

The collector seeds 12 directions: from ALA to NQZ, CIT, SCO, GUW, AKX and KGF, and from NQZ to ALA, CIT, SCO, GUW, AKX and UKK.

**Data in production.** A redacted extract of the Neon production branch taken on 2026-12-12 at 09:32 UTC ([neon-production-snapshot-2026-12-12.json](evidence/neon-production-snapshot-2026-12-12.json)) shows 15,583 Travelpayouts v3 snapshots and 112 SerpApi Google Flights snapshots, which makes 15,695 real rows and no demo rows across 12 active routes. The same extract lists 48 collection runs: 39 completed and 9 partial (morning SerpApi slots where some results had no price), with none failed. It also confirms the Numeric(12,2) money columns and the four CHECK constraints added by migrations 001 and 002. The workflow can still fall back to SQLite when it runs without PostgreSQL, and the 1,259 snapshots in PR #31 come from an older backup of 2 December, which is a different dataset.

## Change history and open work

The data isolation work in issue #20 went through PR #24 (commit 9bb305b, merged at 14d5707). Date isolation (issue #21) is in commit 16c3382 and operator access (issue #22) in 809c658; [PR #25 was closed without a merge](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/25), and both changes reached main through commit 1741933. The verification plan (issue #14, PR #27), the research update (issue #13, PR #28) and the technology rationale (issue #11, PR #29) reached main through PR #18 at 199914d. PR #23 has no issue number, and PR #30 mentions issues #20–#22 while its commit 6f5a1d2 does not.

On the board, Todo held 15 items (issues #1–#10, #12, #15 and #16, and PRs #19 and #31), In Progress was empty, and Done held 16 items: the six closed issues above and ten pull requests. PRs #17 and #25 in Done were closed without merging, and none of the six closed issues had a recorded peer approval.

[Main was not protected](https://github.com/Swoksaar0/airfare-monitoring-kz/tree/main) and the baseline had no PR template. Between eff0844 and 993303b, 26 of the 34 non-merge commits referenced an issue. The board showed assignees, but there were no Priority, CLO or Due Date fields, no WIP limits, and no record of edit permissions or of how commits reached main.

## Risks at kickoff

Bekbauly will check cache identity, provider gaps and how much independent history we have before running the time-based experiment (tracked in issue [#35](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/35) against the 30-day / 100-pair verification floor). Dinmukhammed will test the live client against the shared fixture and, together with Bekbauly, confirm that alerts actually reach a device. The [interview protocol](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/docs/USER_DISCUSSIONS.md) is ready, but the 3–5 interviews in issue [#2](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/2) have not taken place yet, and the [feedback log](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/docs/SUPERVISOR_FEEDBACK.md) is waiting for the supervisor's comments (issue [#15](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/15)). Dinmukhammed owns the board setup in issue [#8](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/8), and Bekbauly collects the submission evidence in issue [#16](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/16), with Dinmukhammed as reviewer.

To check the starting state yourself, run:

```sh
git rev-parse "prob-period-1^{commit}" "993303b^{commit}"
git ls-tree --name-only 993303b
git diff --stat 993303b HEAD
```
