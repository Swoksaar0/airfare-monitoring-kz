# Airfare Monitoring KZ: Agreed MVP

Version of 2026-12-15 (Track B, CLO1 and CLO3). Both students approved this scope in [PR #32](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/32) on 14 December. Traveler interviews ([#2](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/2)) and supervisor feedback ([#15](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/15)) remain open, so issues [#1](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/1) and [#4](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/4) stay open until they are confirmed. The live integration checks are tracked in [#33](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/33) and [#34](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/34). See also the [charter](CHARTER.md) and the [requirements](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/docs/REQUIREMENTS.md).

The MVP is built around one user journey: choose a trip, look at its price history and set an alert. A Must Have item blocks the first release until its test passes and the other student has reviewed the change. The Should Have item can wait. The 120-second delivery window is our proposal.

| ID | Element | Priority | Definition of Done |
| --- | --- | --- | --- |
| MVP-1 | Charter and workspace | Must Have | Each student has edited a board card and has one merged pull request approved by the other. The README links to the charter, MVP and prior-work files, and those link to the issues, with no broken links. SC-2 passes. |
| MVP-2 | Route and departure date (FR-01/02) | Must Have | The app lists the 12 seeded directions, treats the reverse trip as a separate route and accepts only a valid future date. The selection carries over to the history and alert screens. |
| MVP-3 | Controlled collection (FR-03/11/12) | Must Have | A price of 22,000.25 KZT, its provider and UTC times are stored exactly; an unknown source time stays empty. An unauthorized request gets 401 and triggers no provider call. An empty reply and a timeout are recorded as one empty result and one error, with no quote saved. Replays add no rows, and demo data is excluded. |
| MVP-4 | History and comparison (FR-04/05/06/09) | Must Have | SC-5 passes, with prices in collection order. Each quote shows when it was collected, its source time (or "unknown") and whether it is stale. The median excludes the current quote. Loading, empty and error states look different, and an HTTP 500 never produces a price. |
| MVP-5 | Alert rules (FR-07) | Must Have | A user saves rules for two dates on one route and disables one; after reopening, only that rule is inactive on the server. A missing or inactive route returns 404, a past date or a non-positive amount returns 422, and no rule is created in either case. |
| MVP-6 | Push delivery (FR-08) | Must Have | The device receipt from SC-6 matches its event ID within 120 seconds. A replay, or a lower fare after the rule was disabled, sends nothing. A forced FCM failure is logged once and nothing reaches the device. |
| MVP-7 | Saved directions (FR-10) | Should Have | A starred route survives an app restart and can be removed again. Favorites never create alert rules. Postponed if it delays any Must Have. |
| MVP-8 | Booking, wider coverage, iOS and purchase advice | Won't Have (v1) | A check of all screens, release files and links confirms there is no booking or payment flow, no iOS release, no coverage or "best day to buy" promise, and no unvalidated prediction. |

## Why some features wait

Booking and payments would add security and settlement work that is unrelated to the main question of the project. Providers often leave out baggage and fare-class details, so we cannot promise complete coverage either. An iOS build would double the device testing before the Android version is even connected to the API, and favorites can wait whenever they compete with a Must Have.

The price model is evaluated separately from the product. We use a time-based split and compare linear regression or a random forest with two baselines, the earlier median and the last observed price, on the same cases. If there is not enough data, or the model does not achieve a lower mean absolute error on held-out data, the app keeps the descriptive view.

## How we will check the trickier items

For MVP-4 we use a [fixed test fixture](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/backend/tests/fixtures/issue21_mobile_contract.json) with the clock set to 2026-12-01 12:00 UTC. For the 8 December departure, the 19,000.99 KZT quote with an unknown source time must not replace the verified current price of 22,000.25 KZT, and the earlier median is 25,000.50. For 9 December, two cached quotes give no verified current price, and 10 December has an empty history. After that we compare the Android app with the live API on two future dates (issue [#33](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/33)).

For MVP-5 and MVP-6, the backend can already create alerts, but disabling them on the server still has to be built. The delivery test starts with a new active rule and a fresh, verified, real quote equal to its threshold for the same route and date. We log the event ID, send attempts and device receipts, but never the device tokens (issue [#34](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/34)).

## Review checklist

The issue number goes into every work commit and pull request title. A pull request lists the acceptance test, the commit, how to roll back, and the approval of the other student: Dinmukhammed reviews backend changes, and Bekbauly reviews client and cloud changes. Backend or collection changes rerun all SC-4 suites, Neon changes rerun the dispatch tests, and Flutter changes rerun the tests, static analysis and the release Web build. For documents we check the links. Commands, totals, failures and retests are recorded, and nothing may fail. The reviewer also tries one successful and one failing scenario for each changed flow and compares the documentation with the repository.

[PR #19](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/19) (linked to issue [#6](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/6)) already shows date-aware history and local rules in the Web demo. Closing MVP-6 requires the device delivery test described in the [verification plan](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/docs/VERIFICATION_PLAN.md) (VT-09). The starting state is described in the [prior-work snapshot](PRIOR_WORK.md).
