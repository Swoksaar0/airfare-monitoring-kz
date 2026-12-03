# Price history and observation identity (Issue #21)

## API

`GET /api/v1/routes/{route_id}/history?departure_date=YYYY-MM-DD&only_fresh=false`

`GET /api/v1/routes/{route_id}/analytics?departure_date=YYYY-MM-DD`

Both endpoints require a valid calendar date; a missing or malformed date returns 422. An unknown route returns 404. A known route/date without history returns an empty history list and analytics with `INSUFFICIENT_DATA`. Historical departure dates are allowed by these read endpoints. The history endpoint defaults to `only_fresh=true`; `false` also includes unverified and expired observations. Demo rows are excluded in both cases. Prices are JSON numbers in KZT, not decimal strings. Nullable carrier, flight and source timestamps stay nullable. Stored naive timestamps represent UTC.

## Comparable offer context and identity

The v2 observation key is a SHA-256 hash of a versioned JSON array containing route ID, departure date, provider, currency, carrier, flight number, departure timestamp, transfers, the exact two-decimal price, and an identity discriminator:

- Known source time: normalized UTC source instant. Repeated collection of the same source observation does not create a new independent row.
- Unknown source time, cached response: an unknown-cache discriminator with the original collection instant. Only consecutive identical offers within the configured window from the episode start are merged, within the same route/date/provider/currency. A changed offer or an expired window starts a new episode.
- Unknown source time, non-cached response: collection timestamp. These remain unverified and cannot qualify as confirmed current prices.

A different price, offer context or known source instant has a distinct key. The provider's raw payload hash is provenance metadata, not an observation identity. The same context is not proof of identical fare conditions (for example, baggage and fare class may not be supplied). Cross-provider prices are kept distinct. An unchanged cached offer without a source timestamp cannot establish that a new independent source observation took place.

## Provider context checks

Travelpayouts single-date and SerpApi replies must match the requested departure calendar date; Travelpayouts monthly quotes must fall in the requested month and collection horizon. Compare the calendar date as provided before converting offset-aware timestamps to UTC. Malformed or missing departure dates and invalid explicit transfer counts are rejected before selecting the cheapest candidate. Missing transfer fields retain the existing zero default; an explicit count must be a nonnegative integer within the database integer range. Invalid candidates contribute to error counts without discarding valid candidates in a batch.

SerpApi cache use remains enabled. Its `search_metadata.created_at` with an explicit offset or UTC suffix is the original search-time proxy, not proof of airline inventory freshness. `is_cached=true` conservatively indicates that cache use is possible. Missing or invalid search time remains null and cannot establish freshness; repeated observations use the existing cache-episode rule. No extra requests or `no_cache` override are introduced. See [SerpApi Google Flights API](https://serpapi.com/google-flights-api). Earlier stored SerpApi timestamps and keys are not retroactively repaired by this change.

## Legacy records and concurrency

The collector matches legacy rows using their comparable context without requiring a v2 key. PostgreSQL collection runs use a transaction-scoped advisory lock; this serializes cooperating collection writers and does not protect unrelated direct SQL writers. Existing keys and rows are retained. A replay updates the matching observation's `last_seen_at` and `seen_count`, rather than its original collection timestamp.

History and analytics group rows using the same identity and cache episode rule at read time, including legacy rows with different persisted keys. Previously collapsed price changes cannot be reconstructed without original observations. The representative is the earliest collected row, with ID as the tie-breaker. The history response sums legacy group `seen_count` values and reports the greatest last-seen timestamp; these counts are reported sightings, not independent market observations. Read-time grouping does not update or delete database records. Rows whose monetary value cannot be used to build an observation identity are excluded from these grouped reads. Physical snapshot counts in database reports can differ from grouped API counts. A replay does not refresh the original observation's freshness or move its chronological position.

## Historical comparison

An observation is historically verified if its source timestamp is not later than collection and is within the configured freshness window at collection. A current confirmed price additionally requires the stored freshness flag and a source timestamp within the freshness window now. The current candidate is the latest qualifying representative by collection time and ID. The window defaults to 48 hours (`CACHE_FRESHNESS_HOURS`).

The historical median excludes the current candidate and any later representatives, includes earlier verified observations even after they expire, and does not weight by `seen_count`. With no verified current price, or no prior verified observation, the assessment is `INSUFFICIENT_DATA`. The verified `total_observations` counts the current candidate and its eligible priors, or zero when no current candidate exists. The linear estimate uses prior observations only; with one prior observation or a constant predictor it falls back to that price or the prior mean, respectively. Assessment thresholds are at or below 92% of the median (`LOW`) and at or above 108% (`HIGH`); other comparisons are `TYPICAL`.

An out-of-range or non-finite linear estimate falls back to the median of the prior observations (valid quote range 0.01–10,000,000 KZT). This is a defensive descriptive estimate, not a validated forecast.

The separate `latest_observed_*`, `observed_historical_median_kzt` and `observed_total_observations` fields include unverified grouped observations. They describe observed offers, not verified current market prices. The latest observed price is selected by original collection order, not by replay time.

## Verification

Run `python -m unittest discover -s tests -v` from `backend`. The suite includes required-date, route/date isolation, replay, sparse history, constant history and hand-calculable median checks. The standalone `tests/check_issue21_postgres.py` must be run against a dedicated empty PostgreSQL database as required by that script. Before deployment, review the actual database schema and legacy records and run the mobile contract tests on the current Flutter branch. Do not apply destructive cleanup to the production database as part of read-time grouping.

## Mobile integration fixture

`tests/fixtures/issue21_mobile_contract.json` contains deterministic JSON responses from the backend with a fixed test clock and fictional prices in an isolated test database. It covers mixed verified/cached history, a repeated source observation, cached-only history and an empty date. The regression test compares the fixture to the actual HTTP responses. For mobile tests, use the fixture clock as the injected `now` value and the selected case's departure date. `history_all` contains observed offers; only `analytics.current_min_price_kzt` represents the confirmed current price. A client-side median over `history_all` is an observed median, not the verified historical median. The Flutter consumer tests must still be run on the mobile branch.
