# Booking analytics integration

Maintained for the DEPI flight team, 23 November 2026. This extends the original
six-table batch and Kafka landing pipeline with reference booking ETL, external
weather, an analytical star, PostgreSQL publication and a Power BI project.

## Execution and current verification

The current DAG also reads the last committed checkpoint before building the
mart. Explicit full/incremental modes, transactional upserts and recovery are
documented in [analytics load modes](analytics_load_modes.md). The dated results
below describe the original full-refresh implementation.

```text
load_flight_tables -> register_streamed_bookings -> fetch_airport_weather
  -> prepare_booking_reference -> build_booking_mart -> publish_analytics

Kafka events -> HDFS Parquet -> latest booking snapshot ----^
```

All six DAG tasks succeeded in two runs after resolving setup issues. The
independent PostgreSQL readback reconciled the latest Spark snapshot:

| Saved snapshot metric | Result |
|---|---|
| Snapshot ID | 20261123T092833412228Z |
| Total bookings | 973 |
| Batch bookings | 4 |
| Kafka bookings | 969 |
| Cancelled bookings | 198 |
| Collected synthetic fares | 36900 EGP |
| Complete details and external weather matches | 180 |
| Seed collected fares | 4700 EGP |

The refresh helper exited with code 0 and PASS for
`analytics_f5411b56344647ef9bc6c3bc0b4ae16a`. The earlier run
`analytics_integration_20261123` also ultimately succeeded. Logs remain under
`airflow/logs/dag_id=hdfs_to_hive_batch_pipeline/`. These are saved snapshot
counts, not a fixed expected total for a continuously growing stream.

Initial debugging exposed a Python 3.8 worker / 3.12 driver mismatch from a
Python-backed reference DataFrame; reference ingestion now uses a JVM Dataset,
keeping SQL transformations free of Python workers. C: then ran out of space
and disconnected Spark. After space was freed and Docker restarted, all services
and the expanded DAG were validated. An exact decimal type for departure delay
was also carried through the serving schema. These resolved attempts remain in
the logs; they were not erased to present a clean history.

The Power BI project was generated from the successful export, and all 20 PBIR
JSON files passed the official Microsoft schemas. Power BI Desktop subsequently refreshed all eight tables, rendered both pages
and passed the batch-source slicer reconciliation; see the
[Desktop verification and presentation limits](../powerbi/README.md#verification-on-23-november-2026). Talend Studio import/build was pending at that time; Studio and exported-job
verification completed on 25 November, as recorded in the update below. Do not treat generated definitions as proof of either application
validation.

## Reference ETL and source contracts

`data/booking.csv` explicitly links each of four synthetic bookings to passenger,
flight, ticket and payment references. Its grain is one booking per row. Inputs
reconcile to fares 7600 EGP, one cancelled booking, and 4700 EGP of Confirmed/Card
fares labelled collected by this synthetic payment model. These are demo
financial attributes, not real transactions or a refund/accounting ledger.

`talend/FlightReferenceETL.java` checks the CSV contract, foreign keys, unique IDs,
status, ISO timestamp, amount and currency, trims values and normalizes fares.
Airflow executes its Java 11-compatible jar with the installed Java 17 runtime.
The same method is embedded in an importable native Talend `tJava` job archive.
Java execution and rejection tests passed; Studio import/build subsequently
passed on 25 November 2026. See
[Talend component instructions](../talend/README.md).

New Kafka messages retain all original landing fields and add contract_version=2,
flight_id, ticket_id, payment_id, fare_amount, currency and booking_timestamp.
They use the reference flights, passengers and tickets rather than unrelated
random US entities. Their departure dates are the historical reference flight
dates; booking_timestamp records event creation now. This is deliberate demo
data, not a plausible real booking lifecycle.

The landing consumer contract and checkpoint paths are unchanged. Additional
fields remain in raw_payload and are parsed by the mart. No replay or checkpoint
deletion is required. Older messages retain their original values. Their
ticket/payment dimensions use an explicit Unknown member, fares stay null,
and details_complete is false. Unknown amounts are never imputed as real sales.

## External weather

`scripts/fetch_airport_weather.py` requests the four airports for the four
reference flight dates from the Open-Meteo Historical API, specifying ERA5,
daily mean temperature, precipitation sum, maximum wind speed and WMO weather
code, with Cairo timezone and km/h. A live request returned all 16 unique
airport/date records. The raw responses, URLs, units and fetch time are retained
in `outputs/analytics/weather_provenance.json`.

This is daily reanalysis at the airport coordinates, not a sensor observation or
weather at the departure minute. Attribution: Open-Meteo and ERA5 / Copernicus.
There is no secret key in the repository or fabricated fallback on request
failure. Retries are bounded, missing values/incorrect units fail the task, and
upstream failure prevents mart publication. The data and recorded provenance
are generated outputs and ignored by Git; a fresh setup fetches them again.
See [API documentation](https://open-meteo.com/en/docs/historical-weather-api).

## Star model and validation

Hive database: `flight_analytics`. Export directory: `outputs/analytics/`.

| Table | Primary key | Meaning |
|---|---|---|
| fact_booking | booking_key | Latest booking within source namespace |
| dim_passenger | passenger_key | Reference or explicit legacy passenger identity |
| dim_flight | flight_key | Reference flight or stable legacy flight identity |
| dim_ticket | ticket_key | Ticket attributes and Unknown key 0 |
| dim_payment | payment_key | Synthetic payment attributes and Unknown key 0 |
| dim_airport | airport_key | Egyptian references plus known legacy US airports |
| dim_date | date_key | Travel date in Cairo time |
| dim_weather | weather_key | External airport/date snapshot and Unknown member |

Kafka events are reduced to the latest row per booking_id using Kafka timestamp,
partition, offset and event ID as a deterministic order. The topic currently has
one partition. Batch and Kafka booking IDs have separate booking_key namespaces.
The model does not claim to resolve arbitrary business ordering across multiple
Kafka partitions. Legacy hash keys preserve actual attributes; they do not guess
matches to the Egyptian samples.

Spark checks fact uniqueness, dimension key uniqueness, all eight foreign-key
relationships and the seed count/fare/cancellation/collected totals. V2 messages
must satisfy the reference IDs and monetary contract. CSV exports are bounded to
100000 rows per table for this local demo. At scale, replace local CSV serving
with an appropriate analytical warehouse rather than raising the limit blindly.

The manifest contains snapshot ID, counts, exact ordered schemas and SHA256 for
each CSV. `load_analytics_postgres.py` verifies these before loading a separate
database `flight_analytics`, schema `analytics`, on the existing postgres service.
It replaces only these generated analytics tables inside one transaction,
enforces primary/foreign keys, reconciles aggregate totals and writes a refresh
audit. Airflow's own database remains separate. No new PostgreSQL host port is
published. Current connection values are local demo credentials inherited from
the existing stack; production must use separately managed restricted accounts.

## Run

From the flight component root, use the normal start helper so the additional
reference, script, export and Talend mounts are available. A checked-in jar is
provided; rebuilding it requires JDK 11+ as documented in the Talend README.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_flight_pipeline.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\refresh_flight_analytics.ps1
```

Only after the helper reports PASS, generate/open the report from the repository
root. Report definitions can be prepared from the static contract before data
exists, but Refresh needs the actual successful CSV exports.

```powershell
.\.venv\Scripts\python.exe depi_flight_pipeline/powerbi/build_powerbi_project.py
```

Open `powerbi/FlightAnalytics.pbip` in Power BI Desktop, click Refresh and inspect
both pages. The file import is a snapshot; it is not live streaming or an
automatic cloud publication. Avoid refreshing while another mart build is
replacing CSV files. See [report measures and refresh instructions](../powerbi/README.md).

After success, from `airflow/`, independently query the saved warehouse:

```powershell
docker compose exec -T postgres psql -U airflow -d flight_analytics -c "SELECT * FROM analytics.booking_overview;"
docker compose exec -T postgres psql -U airflow -d flight_analytics -c "SELECT snapshot_id,loaded_at FROM analytics.refresh_audit ORDER BY loaded_at DESC LIMIT 3;"
```

## Verification that already passed

Nine local tests execute the real Java reference jar and validate external
weather response handling. They reject duplicate booking IDs, orphan passenger
references, negative fare, mixed currency, missing external values and incorrect
weather units, and check the complete 4 by 4 weather grid and provenance. These
tests use isolated synthetic copies/mocked API responses, while the separate
live weather fetch above used actual external responses. See [test instructions](../tests/README.md).

The original 34-page manual describes the earlier batch/streaming snapshot.
The weather, star schema and PostgreSQL publication described here now have
execution evidence; the remaining Desktop and Studio checks are stated above.
Use this guide with the historical manual until its full revision is issued.

## Talend execution update, 25 November 2026

Studio import and execution and the exported Windows launcher have now passed;
see [Talend verification and export requirements](../talend/README.md#studio-and-standalone-verification-on-25-november-2026).
The `prepare_booking_reference` task now invokes the Studio-exported job via
`run_talend_reference.sh`, overriding its two contexts for Docker paths. The
original handwritten jar is retained for reference tests. Earlier statements
about unavailable Studio describe the 23 November state, not this update.

### Explicit weather replay when Docker cannot reach the API

On 25 November, Windows could reach Open-Meteo but the container TCP connection
and Docker Hub metadata request timed out. An explicit alternate start mode is:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_flight_pipeline.ps1 -SkipBuild -ReplayWeather
```

This fetches all four actual API responses from Windows into ignored
`outputs/weather_input/`, then configures `WEATHER_REPLAY_PROVENANCE` in Airflow.
The weather task reprocesses those responses, requires exact matching request
URLs for the current references and dates, applies the same units/null/grid
checks, and preserves the original acquisition timestamp. Output provenance
records `processing_mode=recorded_response_replay` and a separate processing
time. It does not claim a fresh API request from the container. Missing or
incompatible provenance fails; there is no automatic or fabricated fallback.
Omit `-ReplayWeather` on the next startup to return to direct container requests.
Run this helper again to acquire newer responses before a replay-based refresh.
