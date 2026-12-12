# Airfare Monitoring KZ — Documentation Index

## Track B Governance & Iteration Documents (12 December 2026)

| Document | Purpose | Related issue |
| --- | --- | --- |
| [CHARTER.md](CHARTER.md) | Project Charter, stakeholders, scope boundaries, success criteria (SC-1..SC-7), and Track B rules | [#1](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/1), [#4](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/4) |
| [MVP.md](MVP.md) | Agreed MVP table (Must Have / Should Have / Won't Have), acceptance examples, and review gate | [#1](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/1), [#4](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/4) |
| [PRIOR_WORK.md](PRIOR_WORK.md) | Iteration baseline (`993303b`), inventory, issue-to-PR lineage, and open risks | [#9](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/9), [#16](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/16) |
| [neon-production-snapshot-2026-12-12.json](evidence/neon-production-snapshot-2026-12-12.json) | Redacted Neon `production` branch counts (`15,695` real rows, `0` demo rows), `collection_runs`, and verified `CHECK` constraints | [#10](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/10), [#14](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/14) |
| [pull_request_template.md](../.github/pull_request_template.md) | Repository PR template enforcing issue links, QA records, rollback notes, and independent peer approval | [#8](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/8) |

---

## First pre-defense documentation (historical checkpoint baseline)

> **December update:** the October checkpoint is preserved below; see the [updated verification plan](VERIFICATION_PLAN.md#2-december-2026-verification-and-evaluation-addendum), [repair evidence](VERIFICATION_RESULTS.md#2-december-2026-backend-repair-evidence) and [risk update](PROJECT_PLAN.md#2-december-2026-risk-and-milestone-update).

Prepared on 23 October 2026 for the 24 October checkpoint. All documents are drafts for review by both students and the supervisor. A document being present does not mean that its acceptance criteria or review have been completed.

| Material | File | Related issue |
| --- | --- | --- |
| Critical literature review: 14 sources, 10 scholarly publications | [LITERATURE_REVIEW.md](LITERATURE_REVIEW.md) | [#7](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/7), [#13](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/13) |
| December backend/data literature addendum | [LITERATURE_BACKEND_REVIEW.md](LITERATURE_BACKEND_REVIEW.md) | [#13](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/13) |
| Existing services: 3 systems × 8 criteria | [EXISTING_SYSTEMS.md](EXISTING_SYSTEMS.md) | [#3](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/3) |
| Technology choices: October comparison and December update (six decisions; hosting, scheduling and planned ML included) | [TECHNOLOGY_COMPARISON.md](TECHNOLOGY_COMPARISON.md#2-december-2026--technology-decision-update) | [#11](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/11) |
| Proposal and scope | [PROJECT_PROPOSAL.md](PROJECT_PROPOSAL.md) | [#1](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/1) |
| Functional/non-functional requirements | [REQUIREMENTS.md](REQUIREMENTS.md) | [#4](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/4) |
| Architecture with current components, ERD and target data flow | [ARCHITECTURE.md](ARCHITECTURE.md) | [#5](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/5), [#12](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/12) |
| Verification plan and executed outcomes | [VERIFICATION_PLAN.md](VERIFICATION_PLAN.md), [VERIFICATION_RESULTS.md](VERIFICATION_RESULTS.md) | [#14](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/14) |
| Milestones, risks, and dependencies | [PROJECT_PLAN.md](PROJECT_PLAN.md) | [#8](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/8) |
| User discussion protocol and evidence template | [USER_DISCUSSIONS.md](USER_DISCUSSIONS.md) | [#2](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/2) |
| Primary Flutter/Dart prototype | [mobile/README.md](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/mobile-app/mobile/README.md) | [#6](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/6) |
| Supervisor feedback record template | [SUPERVISOR_FEEDBACK.md](SUPERVISOR_FEEDBACK.md) | [#15](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/15) |

Architecture diagrams were corrected against GitHub source snapshots on 24 October 2026. See [ARCHITECTURE.md](ARCHITECTURE.md) for the current/target distinction and reproducible diagram sources.

Earlier optional HTML visual reference: [prototype/README.md](prototype/README.md). The application framework remains Flutter/Dart.

See [BRANCH_WORKFLOW.md](BRANCH_WORKFLOW.md) for ownership and checkout instructions. Flutter source is maintained in `mobile-app`; the shared backend baseline is intentionally retained here.

## Remaining checkpoint evidence

- Conduct and record 3–5 real discussions with potential users, or obtain substantive agreement with a real client.
- Review the 14-source literature draft (10 scholarly publications and 4 technical documents); verify the limited-access entries, individual reading notes, analysis and proposed allocation between students.
- Review the documented 3-system, 8-criterion comparison; record peer comments and verify coverage separately in the pilot.
- Review the three technology decisions and their three candidates each; record agreement and implementation implications.
- Review the clickable prototype with both students and real users, record findings, and revise the scenarios.
- Obtain actual supervisor comments and record actions.
- Review the drafts, link artifacts to tasks, provide repository access, and identify the agreed submission revision with `pre-defense-1`.

The review contains attributed literature findings and proposed project inferences. No completed interviews, supervisor approvals, native-device verification, student reading/peer review, or final acceptance are claimed.


Verification updated on 12 December 2026: issues `#11`, `#13`, `#14`, `#20`, `#21`, `#22` and post-merge audit PR `#30` are integrated on `main` (`993303b`), with `68/68` backend unit/integration tests, `16/16` offline diagnostics, `7/7` Neon Function tests, and redacted Neon `production` database counts (`15,695` real rows, `0` demo rows) verified. Open items remain tracked in `#1`, `#2`, `#4`, `#6` / Draft PR `#19` (`mobile-app`), `#8`, `#15`, `#16`, FCM delivery, and PR `#31`.
