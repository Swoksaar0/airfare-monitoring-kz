# First pre-defense documentation

> **December update:** the October checkpoint is preserved; see the [updated verification plan](VERIFICATION_PLAN.md#2-december-2026-verification-and-evaluation-addendum), [repair evidence](VERIFICATION_RESULTS.md#2-december-2026-backend-repair-evidence) and [risk update](PROJECT_PLAN.md#2-december-2026-risk-and-milestone-update).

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


Verification updated on 24 October: Flutter has 17 passing checks; backend diagnostics record 6 PASS and 10 FAIL. See the linked results for limits and open defects #20–#22.

The December material documents open backend candidate PRs #24–#26, not a merged release. Existing documentation and Flutter draft review gates remain.
