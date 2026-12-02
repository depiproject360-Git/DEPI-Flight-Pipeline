# Sandbox payment validation — 1 December 2026

## Verified

- 12 PostgreSQL/HTTP integration tests passed using isolated temporary databases;
  no operational bookings were truncated. This includes payment rollback/outbox,
  concurrent inventory and duplicate notifications, HMAC/freshness/amount/currency
  tampering, ownership, CSRF/cashier permissions, cash receipts, expiry and refunds.
- Live HTTP sandbox smoke created Card booking `8000000000000003` and Cash booking
  `8000000000000004`. Card was simulated Paid; Cash was collected then cancelled.
  Real Kafka ACKs were verified. No bank was contacted or money moved.
- The updated Spark mart completed all reference, foreign-key, unique-grain and
  seed-total checks, using existing prepared reference/weather inputs. It produced
  snapshot `20261201T130925265954Z`: 39,792 bookings, 9,941 cancelled,
  7,021,100.00 EGP simulated collected, 38,999 weather-matched/details-complete.
  These are whole-snapshot historical totals, not just the two smoke bookings.
- PostgreSQL publication independently reconciled the same totals. The separate
  `validate_analytics.py` readback verified Card Paid/Confirmed/1500 EGP and Cash
  RefundPending/Cancelled/zero collected, with sandbox mode and correct methods.
  This verifies HTTP -> Outbox -> Kafka -> HDFS/Hive -> Spark -> PostgreSQL.
- [Million-payment evidence](payment_scale_validation_20261201.json): PASS,
  2,250,000 event rows, 1,000,000 unique final bookings, 70 Gold groups. An independent
  CSV readback verified run identity, total bookings and collected/refunded amounts.
- Python compilation, frontend JavaScript module parsing, static HTML element
  references, local documentation links and whitespace checks passed.
- Final portal health reported database ready and Kafka connected.

## Boundaries

This was a direct mart build/publication using existing reference/weather inputs,
not a new full six-task Airflow DAG/weather fetch. Historical streaming data has
many small files; its mart refresh took much longer than the separate partitioned
payment benchmark. The benchmark's 143.45 seconds must not be quoted as the
operational mart refresh duration or as Kafka/API throughput.

The computer-use browser host was unavailable. New UI layouts were not visually
verified; HTTP asset/routes and JavaScript parsing were checked. Power BI Desktop
was not refreshed in this validation. Existing CSV import is header-based without
a fixed column count; the collected-amount field retains its name. New payment
scale data is a separate CSV import, not an automatically added PBIP page.

See [payment setup and security](../booking_portal/README.md),
[Arabic explanation](payment_architecture_ar.md), and
[Big Data run/import instructions](payment_big_data.md).
