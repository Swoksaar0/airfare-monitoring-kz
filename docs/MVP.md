# Airfare Monitoring KZ — Agreed MVP

**2026-12-12.** Track B, CLO1 and CLO3. This release scope is ready for review under [#1](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/1) and [#4](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/4). Formal confirmation and the live integration checks remain open. See the [charter](CHARTER.md) and [requirements](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/docs/REQUIREMENTS.md).

A traveler chooses one trip, checks its observed fare history and sets an alert. A Must Have blocks v1 until its acceptance check passes. The Should Have can wait. The 120-second delivery window is a proposed test condition.

| ID | Element | Priority | Definition of Done |
| --- | --- | --- | --- |
| MVP-1 | Charter and workspace | Must Have | Each student edits a card and authors one merged PR approved by the other. Follow README links to the charter, MVP and prior work, then to each issue. Require zero broken links and pass SC-2. |
| MVP-2 | Direction and departure date (FR-01/02) | Must Have | List 12 distinct directions. Preserve the chosen direction and valid future date across history and tracking. Reject past or invalid input. |
| MVP-3 | Controlled collection (FR-03/11/12) | Must Have | Store 22,000.25 KZT, provider and UTC times exactly. Keep missing source times null. Unauthorized requests yield 401 and zero provider calls. One empty reply and one timeout yield one empty result, one error and zero quotes. Replay adds zero independent rows. Exclude demo data. |
| MVP-4 | History and assessment (FR-04/05/06/09) | Must Have | Pass SC-5 in ascending collection order. Show collection time, source time or unknown, and stale status. Exclude the current quote from the median. Show loading on delay, no observations for empty history and retry without a new price on HTTP 500. |
| MVP-5 | Server-backed rules (FR-07) | Must Have | Save positive KZT rules for two dates on one route. Disable one, reopen and verify only that rule is inactive on the server. Expect 404 for a missing or inactive route and 422 for a past date or nonpositive amount. Invalid requests add zero rules. |
| MVP-6 | FCM delivery (FR-08) | Must Have | Match the SC-6 receipt to its event ID. Allow 120 seconds per case. Replay and a lower fare after deactivation each yield zero sends and zero receipts. Force failure on a new rule. Log one failed attempt and zero receipts. |
| MVP-7 | Favorites (FR-10) | Should Have | Save and remove a direction across restarts. Verify zero new alert rules. |
| MVP-8 | Transactions, exhaustive coverage, iOS and purchase advice | Won't Have (v1) | Inspect all fare screens, release files and checkout paths. Require zero payment or booking flows, native iOS releases, inventory or purchase-day guarantees and unvalidated predictions. |

## Release decisions

- Booking and payments add transaction security and settlement obligations. Complete fare and baggage comparisons depend on source metadata that may be missing.
- A native iOS release would expand device testing before Android integration is proven. Favorites can wait if they compete with a Must Have.
- Evaluate Linear Regression or Random Forest separately from the product. Use a time-based split, a prior-only median and a persistence baseline on common cases. Keep the descriptive view if data are insufficient or lower held-out mean absolute error is unproven.

## Acceptance examples

- Freeze the [fixture clock](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/backend/tests/fixtures/issue21_mobile_contract.json) at 2026-12-01 12:00 UTC. On 8 December, distinguish 19,000.99 KZT with unknown source time from 22,000.25 verified current and 25,000.50 prior median. On 9 December, two cached quotes yield no verified current price. On 10 December, expect empty history. Separately compare Android with the live API on two future dates.
- [Alert creation](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/backend/app/main.py) exists. Server deactivation is still required. For MVP-6 start with a new active rule and a verified, fresh, real quote equal to its threshold for the same direction and date. Log event ID, send attempts and device receipts without tokens. See the [trigger condition](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/backend/app/services/collector.py).

## Review gate

Cite the issue in each work commit and PR title. Include the acceptance test, revision, rollback and independent approval. Dinmukhammed reviews backend changes. Bekbauly reviews client and cloud changes. Repeat SC-4 for backend or collection changes, dispatch tests for Neon changes and all tests, analysis and the release Web build for Flutter. Check links for documents. Record commands, totals, failures and retests. Require zero failures. The peer replays a success and failure per changed flow and checks documentation against the tree.

[PR #19](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/19) demonstrates date-aware Web behavior and local rules. [VT-09](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/993303b28684694a8130f914e12448f02e234cf2/docs/VERIFICATION_PLAN.md) requires device delivery evidence to close MVP-6. See [prior work](PRIOR_WORK.md) for the starting state.
