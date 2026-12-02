# Flight project backend/frontend review, 25 November 2026

## Scope

Reviewed the flight component: reference data, Kafka event contract and consumer,
Talend job invocation, Airflow dependencies, Spark mart, PostgreSQL publisher,
Power BI refresh boundary, and the new local booking backend/frontend. Independent
repository applications (media translation, video editing, sales examples and
course notebooks) are outside this flight-project review.

## Findings addressed

| Area | Finding and resulting behavior |
|---|---|
| End-user access | Previously only an analytical report existed. The local Arabic portal now provides flight selection, booking creation/list/search/status filtering and cancellation. |
| Durable event delivery | A database-backed outbox commits booking and event together, then retries Kafka delivery without losing accepted requests. |
| Duplicate submissions | UUID idempotency and request fingerprints serialize retries and reject reuse with a different selection. |
| Inventory concurrency | Flight row locking prevents concurrent requests exceeding simulated capacity. Cancelled bookings release capacity. |
| Connection lifecycle | Integration teardown exposed unclosed psycopg2 connections. A context manager now commits/rolls back and closes each operational connection; analytics reads also close connections. |
| Event ordering | An advisory transaction lock serializes dispatchers so cancellation cannot overtake creation. |
| Input integrity | Reference IDs and values are validated server-side; fares/status/currency/passenger attributes come from server references. Parameterized SQL avoids SQL injection. |
| Browser boundary | Only local Host names, same-origin mutations with JSON/custom headers, allowlisted assets and restrictive CSP are accepted. Client rendering escapes returned values. |
| Time and IDs | Departure times are converted from Cairo to UTC server-side and displayed with an explicit Cairo timezone. Booking IDs remain strings in browser/API responses. |
| Failure UX | In-flight submission disables the button, retries preserve their key, cancellation needs confirmation, errors remain in the relevant dialog, and requests have a finite timeout. |
| Honest freshness | Operational state, queued events and analytics publication time are separate. Kafka ACK does not claim an updated Power BI snapshot. |

## Verification so far

- Seven real PostgreSQL/HTTP integration tests passed in an isolated test database.
  The nine existing reference/weather tests also passed (16 tests total).
- Frontend JavaScript passed Node v24.22.1 --check using the existing VS Code
  embedded runtime; no Node package installation or frontend build is required.
- Local HTTP returned 200 for the page, styles, script and catalog. Health reported
  database=ready and kafka_connected=true.
- Actual API create/retry/cancel smoke test passed and all three events were
  acknowledged by Kafka. Synthetic test bookings: confirmed 8000000000000000,
  cancelled 8000000000000001. Evidence is in outputs/portal_validation.json.
- Browser preview could not initialize: the CUA runtime returned "failed to write
  kernel assets". Responsive CSS, accessible labels, native dialogs, keyboard
  focus styles and HTTP/JS checks are implemented, but rendered appearance and
  click-through behavior have not been visually verified. Do not describe them
  as passing browser QA.

End-to-end readback completed successfully, as recorded below.

## Remaining boundaries

This is a runnable local educational application, not an airline booking system.
It has no per-user authentication/authorization, real inventory, live flight
availability, payment processing, email or ticket issuance. All sample departures
are historical and all passenger identities are synthetic. Public production
deployment requires a separate implementation/review of those capabilities.

Daily reanalysis weather and collected synthetic fares retain the caveats in
[analytics integration](analytics_integration.md). Kafka landing data is continuous;
analytics and Power BI remain snapshots. No public Site was published: the local
service deliberately connects to the existing Docker/PostgreSQL/Kafka stack.

## Complete end-to-end PASS

All six DAG tasks succeeded for `analytics_55d680052a4d45c680852543c7760e36`,
producing snapshot `20261125T090325190504Z`: 6179 bookings, 1469 cancelled,
944500.00 synthetic EGP collected and 5386 complete/weather matches. These are
snapshot metrics, not fixed totals for the continuously growing Kafka source.

`validate_analytics.py` then independently queried PostgreSQL and exited 0:
booking 8000000000000000 was Confirmed with fare and collected_amount_egp both
1500.00; booking 8000000000000001 was Cancelled with cancelled_count=1 and
collected_amount_egp=0. Both had complete reference details. This verifies the
actual HTTP -> durable outbox -> Kafka -> HDFS/Hive -> Spark -> PostgreSQL path,
including reduction of cancellation to the latest booking state.

The user-facing launch helper passed its HTTP readiness check and opened
http://localhost:8090. Operational summary reported two synthetic bookings and
zero queued outbox events. Services were left running. The final Power BI Desktop
Refresh and visual browser QA remain unverified UI steps; do not infer them from
backend validation. Log: outputs/portal_analytics_validation.log.
