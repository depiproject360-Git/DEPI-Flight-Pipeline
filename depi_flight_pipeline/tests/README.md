# Flight analytics verification

DirectQuery generator preservation/failure checks:
`.\.venv\Scripts\python.exe -m unittest discover -s depi_flight_pipeline/tests -p test_powerbi_directquery.py -v`.
These do not execute Power BI or validate a gateway; follow the
[DirectQuery validation steps](../powerbi/directquery.md#freshness-and-verification).

Azure demo packaging and credential boundaries can be checked without Azure or
Docker: `.\.venv\Scripts\python.exe -m unittest discover -s depi_flight_pipeline/tests -p test_azure_demo.py -v`.
The archive test explicitly skips when the actual Studio export is unavailable.
These checks do not establish Azure deployment or a successful cloud DAG run;
see the [cloud validation steps](../deployment/azure/README.md#validation-and-stopresume).

The full/incremental backup chain has isolated roundtrip and failure tests in
`test_flight_data_backup.py`, plus an opt-in real synthetic Docker volume test.
See [backup validation](../docs/data_backups.md#validation); these tests do not
stop the running project or claim a live disaster-recovery restore.

Full/incremental publication tests and their isolated PostgreSQL prerequisites
are documented in [analytics load modes](../docs/analytics_load_modes.md#validation).
`test_analytics_loading.py` skips explicitly without psycopg2 and
`TEST_POSTGRES_DSN`; skips are not evidence of database validation.
The separate `test_incremental_events_spark.py` runs with spark-submit, not
unittest discovery; see the same guide for its isolated HDFS fixture commands.

The scale contract boundary checks are included in unittest discovery.
The actual distributed storage/reconciliation test is run separately with
`scripts/run_big_data.ps1`; see [v03 scale instructions](../docs/big_data_v03.md).
Contract unit tests alone do not establish a Spark or HDFS execution.

The full DAG validates the booking star in Spark before exporting it, then the
PostgreSQL publisher verifies file checksums, inserts the snapshot in one
transaction, enforces primary/foreign keys and reconciles totals. These checks
cover actual saved outputs and relationships, not just service readiness.

The four synthetic seed bookings reconcile to fares 7600 EGP, one cancellation
and collected Confirmed/Card fares 4700 EGP. Continuous Kafka totals vary by
snapshot. Legacy events retain unknown ticket/payment/fare and unmatched weather.

Run meaningful reference rejection tests from the repository root using Python
3.12 and a Java 11+ runtime on PATH:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s depi_flight_pipeline/tests -v
```

If Java is not on PATH, set `JAVA_EXE` to the absolute `java.exe` path for the
current PowerShell session. The tests execute the real packaged Java class and
reject duplicate booking IDs, orphan passenger references, negative fare and
mixed currency in isolated synthetic copies. They do not validate Studio import.

For end-to-end execution, run `scripts/refresh_flight_analytics.ps1` from the
flight component root, then refresh and inspect the Power BI report. The existing
`scripts/validate_streaming.ps1` additionally tests a bounded 10+5-event Kafka
restart scenario and now runs the expanded DAG as part of its check.

The weather suite also verifies explicit provenance replay without network calls,
preservation of acquisition time, and rejection of a mismatched request URL.

`test_scale_serving.py` checks that the Power BI publication gate rejects
mismatched bookings, fare totals, cancellations, group counts, empty snapshots
and snapshots over the 10,000-group serving limit. Distributed publication is
validated separately against persisted HDFS Gold; see the Power BI README.

Booking API/outbox/concurrency/HTTP integration checks live in
[booking_portal/test_portal.py](../booking_portal/test_portal.py) and use an
isolated PostgreSQL database. See the [portal validation instructions](../booking_portal/README.md#validation).
