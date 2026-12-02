# Defense readiness review — 26 November 2026

The updated explanation is `flight_project_documents_v0_2.md`, with Word/PDF copies in `deliverables/defense`. The original supplied v0.1 PDF remains unchanged. The six roles from its final page were confirmed by Ahmed Mosaad in this session. Personal motivations in member briefs are suggested technical talking points, not independently verified personal statements or authorship claims.

## Executed validation

| Check | Result |
|---|---|
| Reference ETL and weather unit tests | 9 passed, including controlled weather fixtures; not a new live weather API test |
| Portal integration tests | 7 passed against an isolated test database |
| Full original Airflow workflow | All 6 tasks succeeded |
| Published warehouse | All 8 table counts matched the manifest; 8 foreign keys verified |
| Published CSV files | All 8 SHA-256 hashes matched the manifest |
| Confirmed and cancelled portal records | Reconciled through HTTP, outbox, Kafka, HDFS/Hive, Spark and PostgreSQL |
| Original reference seed | 4 bookings, 1 cancelled, EGP 4,700 collected |
| HDFS | One live DataNode; no missing or corrupt blocks at review |
| Compose and DAG imports | Configuration valid; no DAG import errors |
| Source validation | 22 Python files parsed; both portal JavaScript files passed syntax checks |
| Power BI definitions | 25 JSON files parsed; 20 TMDL files present |

The full run was `analytics_999290878d504c0ebf125caf4662e0e8`, started **17:45:38 UTC** and ended **18:17:51 UTC** on 26 November 2026 (19:45–20:17 Cairo). Its tasks were `load_flight_tables`, `register_streamed_bookings`, `fetch_airport_weather`, `prepare_booking_reference`, `build_booking_mart` and `publish_analytics`.

Published snapshot: **20261126T181603362529Z**. These are snapshot values, not permanent totals: the synthetic producer continues running.

| Table | Rows |
|---|---:|
| fact_booking | 13,559 |
| dim_date | 5 |
| dim_flight | 797 |
| dim_ticket | 5 |
| dim_airport | 12 |
| dim_payment | 4 |
| dim_weather | 17 |
| dim_passenger | 797 |

The snapshot contains 3,320 cancelled bookings, EGP 2,267,000 collected, 12,766 bookings with weather matches and 12,766 with complete details. Portal operational state was checked separately: three demonstration bookings and zero pending outbox messages. These operational records are not the total synthetic analytics population.

## Fix and performance finding

The refresh helper originally stopped waiting after the explicitly supplied 1,800-second timeout. The DAG continued and succeeded after approximately 32 minutes. **The initial launcher invocation timed out; it did not pass.** Completion was independently observed from Airflow task states and the published database/CSV outputs.

`scripts/refresh_flight_analytics.ps1` now defaults to 3,600 seconds and explains that a waiting timeout neither cancels nor proves failure of the DAG. Its PowerShell syntax was checked. The slow tasks scanned accumulated small streaming Parquet files: registration took approximately 14 minutes and mart construction approximately 14.5 minutes. Compaction and incremental mart processing remain future performance work. Prepare a completed run before the defense rather than promising an immediate full refresh. The existing portable ZIP is a frozen earlier snapshot and has not been silently replaced with this helper change.

## Presentation limits and manual checks

- The documents describe an educational local deployment, not a production airline reservation or payment service. Capacity, payment and ticket behavior must be explained within that scope.
- No million-row throughput benchmark or production availability test was performed. The CSV publisher also has a 100,000-row-per-table guard; scaling beyond it requires deliberate changes and validation.
- Weather is ERA5 daily reanalysis with recorded provenance, including replay support preserving acquisition metadata. It is not live departure weather. Fixture tests do not demonstrate a fresh external acquisition.
- Power BI source files were checked, but Desktop was not freshly driven during this review because application automation was unavailable. Open `FlightAnalytics.pbip`, verify `AnalyticsFolder`, select **Refresh**, check both report pages and save before presenting. Older visual limitations include some clipped card titles and scientific notation for large IDs.
- Talend reference validation passed with the available JDK, but this review did not create a new export from the Talend Studio GUI. Keep the exported job and its libraries together.
- The portable release previously passed an isolated restore on this host. A physical second-PC installation was not performed in this review.
- All 22 pages of the new defense PDFs were visually inspected: 10 pages in the main explanation and 2 pages for each of the 6 members. The existing team handbook remains a separate 17-page document.

## Handoff

Use [the team index](../presentations/README.md) for each member's PDF, editable Word file, speaking script, demo steps and questions. Use [the handbook](team_handbook_ar.md) for machine prerequisites and development setup. Runtime data resides in Docker volumes and exported files; a Git push alone does not back up that state. Preserve the existing portable release and its checksum alongside the separate document package.
