# Backend and airfare research: source review addendum

**Date:** 2 December 2026. **Issue:** [#13](https://github.com/Swoksaar0/airfare-monitoring-kz/issues/13). **Scope owner:** Bekbauly; peer reviewer: Dinmukhammed. **Status:** research notes prepared for student reading and review; individual reading, agreement and peer approval are not yet recorded.

This addendum complements the [October consolidated review](LITERATURE_REVIEW.md), without replacing the UI research or counting the same publication twice. It covers the eight sources allocated to the backend/data workstream (six scholarly publications and two technical documents). The combined corpus remains 14 distinct sources, including 10 scholarly publications. This is a targeted narrative review, not an exhaustive systematic search. The links below were rechecked on 2 December 2026. No paper was reproduced experimentally; no live fare requests were made for this review.

## Source inspection and critical analysis

Findings are attributed to the authors or documentation. The implications for Airfare Monitoring KZ are proposed engineering decisions, not reported research results.

| Source and bibliographic details | Evidence inspected, method and finding | Limitation and project implication |
| --- | --- | --- |
| P1 — Degife & Lin (2023), *Deep-Learning-Powered GRU Model for Flight Ticket Fare Forecasting*, Applied Sciences 13(10), 6032. [DOI](https://doi.org/10.3390/app13106032), [article](https://www.mdpi.com/2076-3417/13/10/6032). | Full article, sections 3–5. Airline-provided records (1,032,215; January 2018–July 2022; 22 destinations) underpin a comparison of GRU with several alternatives. Table 6 favors GRU over LSTM and MLP, among other comparators. | The data scale, geography, access and observation process differ fundamentally from our short cached-quote series. Section 3 does not establish reproducible chronological split boundaries. No open training data are linked. GRU is a later experimental candidate, not a justified initial deployment choice. |
| P2 — Bülbül (2025), *Airfare prediction: Leveraging market data for better decision-making*, Research in Transportation Business & Management 61, 101408. [DOI](https://doi.org/10.1016/j.rtbm.2025.101408), [TRID abstract](https://trid.trb.org/View/2557181), [dataset v2](https://data.mendeley.com/datasets/m5mvxdx2wp/2). | Abstract and author-deposited dataset description only. Supervised regression on US market data from DB1B/T-100; Random Forest is reported as the best compared model. The dataset description records 1,581,278 rows and 26 variables. | The publisher full text was not accessible during this check. Splits, preprocessing and feature availability are not independently verified. Market averages are not the next quote for a fixed departure. Passenger totals, realized market share and target-derived statistics may not be available at prediction time. Do not borrow the reported accuracy or automatically use this dataset to train the Kazakhstan model. |
| P3 — Hewamalage, Ackermann & Bergmeir (2023), *Forecast evaluation for data scientists: common pitfalls and best practices*, Data Mining and Knowledge Discovery 37, 788–832. [Full article](https://doi.org/10.1007/s10618-022-00894-5). | Methodological review and illustrative experiments; section 3.5 demonstrates leakage through whole-series preprocessing and discusses leakage across series. Sections 3–4 emphasize appropriate evaluation and competitive baselines. | Not an airfare-specific experiment and does not establish a minimum sample size for this project. Use shared time cutoffs across routes, training-only transformations, and a held-out chronological period. Do not randomly split our dependent observations. This is a task-specific choice, not a universal ban on all forms of cross-validation. |
| P4 — Zeng, Chen, Zhang & Xu (2023), *Are Transformers Effective for Time Series Forecasting?*, AAAI 37(9), 11121–11128. [Proceedings DOI](https://doi.org/10.1609/aaai.v37i9.26317), [author preprint](https://arxiv.org/abs/2205.13504). | Author text, sections 1, 4–5. The LTSF-Linear family compares simple direct multi-step linear models with then-current Transformers on nine datasets. DLinear decomposes input into trend and remainder before linear prediction. | Proceedings page was blocked; author text was accessible. Long-horizon regularly sampled benchmark series are not irregular airfare observations. Our current linear estimate is not DLinear. Use the paper to justify testing simple models rather than claiming that all neural models are inferior. |
| P5 — Abdella, Zaki, Shuaib & Khan (2021; online 2019), *Airline ticket price and demand prediction: A survey*, Journal of King Saud University—Computer and Information Sciences 33(4), 375–391. [Full article](https://doi.org/10.1016/j.jksuci.2019.02.001). | Survey distinguishes consumer purchase-timing/minimum-price tasks from airline revenue and demand prediction; identifies historical fare and travel dates as common inputs and discusses additional factors. | Foundational taxonomy, not current performance evidence; the discussion of extra signals does not demonstrate benefit on our data. Define the consumer-oriented next-observed-price target. Treat inventory, demand and other unavailable covariates as unknown rather than fabricating them. |
| P10 — Aliberti, Xin, Viticchie, Macii & Patti (2023), *Comparative analysis of neural networks techniques to forecast Airfare Prices*, IEEE COMPSAC, 1023–1029. [DOI](https://doi.org/10.1109/COMPSAC57700.2023.00157), [institutional record](https://iris.polito.it/handle/11583/2980935). | Institutional abstract rechecked; compares traditional regressors and neural methods on an open dataset. Authors favor Random Forest when computational cost and predictive performance are considered together. The October review records the detailed Indian-data experiment and split. | The author manuscript PDF could not be retrieved in this recheck. Detailed table values and split are retained as October findings, not newly verified results. The study does not establish a future-date holdout for our own task. Consider a small tree model after the data-sufficiency gate and compare runtime and held-out error on identical cases. |
| D1 — Skyscanner, *Flights Indicative Prices API — Overview*. [Official guide](https://developers.skyscanner.net/docs/flights-indicative-prices/overview). | Technical documentation describes indicative minima based on cached searches, with up to four days of caching and a separate live-pricing endpoint. | Indicative minima are not guaranteed bookable offers; response scope includes direct and indirect flights. This is a comparison source, not an integrated or licensed source for this project. Use source-specific semantics in labels and comparison groups. |
| D2 — Travelpayouts, *Aviasales Data API*. [Official guide](https://support.travelpayouts.com/hc/en-us/articles/203956163-Aviasales-Data-API). | Technical documentation describes a seven-day search-history cache and endpoint-specific queries. | A request timestamp does not prove when a fare was originally observed. A cache period is not a freshness guarantee for each returned price. Preserve unknown source time and distinguish observed minima from verified current fares. Project access/permission and source coverage must be established separately from the documentation. |

P2 and P10 remain partial-access checks in December. They do not need to be removed or replaced simply to increase the count, but the limitations must remain visible. Four other scholarly works were checked through accessible full article/author text. Technical references are not counted as scholarly publications. The original P6–P9 and D3–D4 allocation remains for the client/UI workstream; their December independent review is not asserted here.

## Synthesis: from published research to project decisions

### Observation versus fare prediction

The literature covers different targets: market-average fare estimation (P2), airline-supplied historical fares (P1), tabular ticket-price regression (P10) and customer purchase timing (P5). These targets cannot be treated as interchangeable. For this project, retain the proposed next daily observed price in KZT for one directional route, departure date and comparable offer context. Distinguish a source-specific route minimum from a particular flight/fare family. When the lowest offer changes carrier or flight, the route minimum may change even if no individual fare changes.

Cached and verified observations must be analyzed separately. D1/D2 explain why a provider response can reflect earlier searches. A missing or failed response is not a zero price or proof of no service. A repeat can document coverage without becoming a new independent label. An unknown source observation time cannot be inferred from departure time or from our request time. No provider-specific maximum cache age establishes a verified observation timestamp.

### Evidence available in the candidate backend

The candidate revision [a728abe](https://github.com/Swoksaar0/airfare-monitoring-kz/commit/a728abe52e593896d0762e9eaf4de8deac508388) is awaiting integration through open PRs [#24](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/24), [#25](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/25) and [#26](https://github.com/Swoksaar0/airfare-monitoring-kz/pull/26). This is not an assertion that the candidate is deployed on Neon or that the client is integrated.

| Research-driven decision | Candidate implementation / evidence | Remaining research or engineering check |
| --- | --- | --- |
| Preserve source/collection/departure timestamps and exact money (D1, D2, P5) | [Collector](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/a728abe52e593896d0762e9eaf4de8deac508388/backend/app/services/collector.py); #20; mocked VT-03/05/12 checks | Audit real source semantics, fare comparability and source coverage; verify deployed migrations. |
| Separate repeats from distinct observations (D2, P3) | [History contract](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/a728abe52e593896d0762e9eaf4de8deac508388/backend/HISTORY_CONTRACT.md); #21; date isolation, deduplication and returning-price regression cases | Reconcile local/cloud overlap; inspect observation-day coverage and source identity before ML extraction. |
| Prior-only statistics and insufficient-data behavior (P3, P4) | [Analytics](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/a728abe52e593896d0762e9eaf4de8deac508388/backend/app/services/analytics.py); #21; VT-07 | Existing descriptive median/linear estimate is not validated ML. Compare actual forecasts on a temporal holdout. |
| Explicit provider outcomes and finite collection budgets (D2) | [Security contract](https://github.com/Swoksaar0/airfare-monitoring-kz/blob/a728abe52e593896d0762e9eaf4de8deac508388/backend/SECURITY_CONTRACT.md); #22 | Confirm deployed behavior and permissions; a crash can leave provider calls unrecorded. |

As of the local collection on 2 December, the reported local counts were 1,259 price snapshots and 2,004 daily sightings across 12 directions. These counts are a project observation supplied from the local terminal, not a new database query for this review. The local collector was separate from the candidate implementation. Neither count is a count of independent labeled training pairs, and the cloud and local counts must not be added without provenance reconciliation.

### Forecasting experiment: proposed order

Follow the December [verification protocol](VERIFICATION_PLAN.md#2-december-2026-verification-and-evaluation-addendum); do not silently redefine its data-sufficiency gate.

| Approach | Why include it | When to evaluate |
| --- | --- | --- |
| Last eligible observed price | Transparent persistence baseline; can reveal whether a complex model merely predicts stable cached prices | First, once comparable labeled pairs exist |
| Prior-only median | Robust descriptive comparator; uses only observations available by the forecast origin | First, on the same cases as persistence |
| Regularized linear regression | Low complexity and interpretable time/route features; a reasonable fitted candidate motivated by P3/P4 | After sufficient temporal coverage |
| Small tree-based model (e.g. Random Forest) | Can represent interactions among route and time features; motivated by P2/P10, not guaranteed to outperform | Compare with the linear candidate on validation data |
| GRU or more complex sequence models | Can use history if genuinely informative sequences exist; motivated by P1 | Defer until adequate independent history and a strong baseline comparison |

All models receive only information available at the forecast origin. Split by collection time with common UTC cutoffs across routes. Fit transformations on training data only; exclude pairs that cross split boundaries and avoid treating a repeated source record/cache episode as independent across splits. Measure held-out MAE in KZT, RMSE, coverage and sample counts on identical cases. Report source/freshness strata, time span and insufficient cases. Do not use a future minimum, later sightings, realized passenger totals or target-derived features. Report no improvement honestly if persistence wins.

The proposed 30 collection-day / 100 eligible-pair screening floor in #14 is a team-review proposal, not a literature-derived guarantee. It has not been evaluated on a frozen dataset. The experiment may need more data, or a narrower target. No training, forecast score, calibrated prediction interval or buy/wait advice has been established.

## Scope and review record

| Issue #13 requirement | Evidence prepared | Remaining gate |
| --- | --- | --- |
| Six sources including four scholarly | Eight backend workstream entries, six scholarly, with four accessible full-text/author-text checks | Student reads and confirms/corrects the notes; P2/P10 full text access limits retained |
| Bibliography, methods, findings, limits, relevance | Structured table with direct links, access status and application | Check interpretation during student review |
| Consolidated 12 distinct sources, eight scholarly | October corpus: 14 distinct / 10 scholarly; no duplicate counting | Review the client allocation and combined synthesis with Dinmukhammed |
| Recency, freshness, sufficiency and leakage | Source semantics and chronological evaluation synthesis, linked to #14 and candidate code | Agree target and evaluation design; validate only after dataset audit |
| Deliverable and peer review | This addendum and the original review | Attach PR link to #13; actual peer review pending |

### Student discussion prompts (not a completed reading log)

- P1/P10: why can a model ranking on a foreign dataset fail on our fixed-departure history?
- P2/P5: what is our target, and which market features are unavailable before prediction?
- P3/P4: why can time leakage make a model appear better than persistence? How is DLinear different from our current descriptive estimate?
- D1/D2: how can a cached fare be observed today without being a fresh price today?

**Student reading/corrections:** pending actual notes. **Peer review:** pending. **Supervisor decisions:** pending. No personal reading, research reproduction, final approval or completed user study is claimed by this addendum.
