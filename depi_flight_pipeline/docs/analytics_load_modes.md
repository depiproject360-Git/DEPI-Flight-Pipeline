# Full and incremental analytics loads

Maintained for the DEPI flight team. Dependencies are the existing Docker stack:
Airflow, Spark/HDFS/Hive, PostgreSQL and psycopg2 in the scheduler image. No dbt
or additional service is required. The PowerShell helper supports Windows
PowerShell 5.1; run from `depi_flight_pipeline/`:

```powershell
# Establish a checkpoint, rebuild Hive analytics and replace PostgreSQL analytics.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\refresh_flight_analytics.ps1 -Mode full

# Apply events after the last successful publication, including cancellations.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\refresh_flight_analytics.ps1 -Mode incremental
```

Airflow's `hdfs_to_hive_batch_pipeline` accepts trigger config
`{"load_mode":"full"}` or `{"load_mode":"incremental"}`. The default remains
`full`, including scheduled daily runs. Choose incremental explicitly; the first
incremental run without a checkpoint fails and asks for full. To change the daily
default, change the DAG's `load_mode` Param after establishing a full baseline.

## Source and destination behavior

| Stage | Full | Incremental |
|---|---|---|
| Reference CSVs, Talend and weather | Read/rebuild all | Read/rebuild all |
| Kafka landing to HDFS | Existing continuous streaming checkpoint | Same independent streaming checkpoint |
| Events consumed by analytics | All landed events | Landed offsets greater than each committed topic/partition offset; all offsets for new partitions |
| Latest booking state | Compute from all valid events | Merge new valid events with the committed latest-event state |
| Hive star and Power BI CSVs | Rebuild snapshot | Rebuild snapshot using merged event state and current references |
| PostgreSQL star | Replace generated tables | Insert new keys and update changed records; leave identical rows untouched |

This is incremental **event ingestion and PostgreSQL publication**, not an
incremental rewrite of every transformation. Reference files have no CDC feed;
they are reread so reference/weather changes propagate to existing bookings.
Hive tables and CSVs remain full snapshots; Power BI still requires Refresh.
Parquet offset filtering avoids reprocessing historical event rows but does not
guarantee that historical files or metadata are never scanned. Existing export
limits still apply: at most 100,000 rows per table.

Booking keys retain source namespaces (`batch:`, `international:`, `kafka:`).
An update or cancellation keeps the same booking key and updates its values;
it does not append another fact row. Latest-event ordering remains Kafka
timestamp, partition, offset and event ID. Arbitrary business ordering across
partitions and Kafka topic recreation/offset resets are not handled; use a full
refresh after a source reset. Physical deletion is not CDC: incremental refuses
a snapshot that removes existing fact keys and rolls back. Use full for hard
deletes. Unreferenced historical dimension members may remain in incremental.
Schema or transformation-contract changes require full.

## Commit and recovery

1. `read_committed_checkpoint` reads PostgreSQL's authoritative
   `analytics.pipeline_checkpoint` into `committed_state.json` before the build.
2. Spark freezes its bounded event input, records observed topic/partition high
   offsets (including invalid landing events), merges valid latest events, and
   writes a new immutable HDFS state under
   `/data/flight_bookings_stream/analytics_state/<snapshot_id>` (a sibling of the
   raw `events/` directory, under the Airflow-owned streaming project directory).
3. Spark validates the star and exports checksummed CSVs plus a manifest. The
   manifest records mode, parent snapshot, offsets, new input event count and
   the candidate HDFS event state. This does **not** advance committed progress.
4. PostgreSQL locks publication, checks the parent snapshot, stages typed CSV
   rows with primary keys, applies upserts, enforces relationships and reconciles
   booking/count/fare totals. Data, refresh audit and checkpoint commit in **one
   transaction**. A stale parent or any failure rolls everything back.

Retrying the publisher for the same committed snapshot is a no-op, even if the
client lost the commit acknowledgement. An uncommitted failed build or publish
leaves the old database checkpoint authoritative; rerunning the DAG reads from
that checkpoint again. Do not manually advance offsets or delete the independent
streaming checkpoint. A publisher retry requires the original manifest and CSVs;
if another run replaced them, rebuild from the committed checkpoint instead.
The DAG serializes runs, and a PostgreSQL advisory lock plus parent check protects
publication. Do not run standalone mart builds concurrently with the DAG.

Candidate HDFS state directories from failed builds and superseded successful
states are retained for recovery; no automatic cleanup is implemented. Never
delete the directory referenced by the current committed checkpoint. Hive/CSV
staging is not transactionally committed with PostgreSQL, so refresh Power BI
only after the helper reports PASS.

Inspect the checkpoint from `airflow/`:

```powershell
docker compose exec -T postgres psql -U airflow -d flight_analytics -c "SELECT committed_at, manifest->>'snapshot_id' AS snapshot, manifest->>'mode' AS mode, manifest->'offsets' AS offsets FROM analytics.pipeline_checkpoint;"
```

## Validation

`tests/test_analytics_loading.py` runs real full/incremental PostgreSQL publication
against a newly created `test_analytics_<uuid>` database, then drops only that test
database. Set `TEST_POSTGRES_DSN` to a local administrative connection with
CREATE DATABASE permission and install psycopg2 in your test environment. Run:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s depi_flight_pipeline/tests -p test_analytics_loading.py -v
```

The command above runs from the repository root. Tests skip explicitly if the
driver or DSN is missing. They cover new bookings, cancellation/update by key,
unchanged-row no-ops, publisher retries, stale parents, schema changes, corrupt
snapshots, orphan rejection, full replacement, and rollback of both data and
checkpoint followed by a successful retry. These database tests alone do not
establish a Spark/HDFS/DAG execution. Use the two refresh commands above for
end-to-end verification and inspect `incoming_events`, offsets and the audit.

The separate `tests/test_incremental_events_spark.py` uses the actual mart event
selection function with bounded synthetic Spark SQL inputs and isolated HDFS
Parquet state. It checks full baseline creation, skipping old offsets, updating
a booking cancellation, a new Kafka partition, replay from an uncommitted
checkpoint and a no-new-events run. It removes only its own UUID test directory.
It is not executed by unittest discovery. From `airflow/`:

```powershell
docker compose cp ../tests/test_incremental_events_spark.py airflow-scheduler:/tmp/test_incremental_events_spark.py
docker compose exec -T airflow-scheduler spark-submit --master "local[1]" --conf spark.driver.host=localhost --conf spark.driver.bindAddress=127.0.0.1 --conf spark.ui.enabled=false /tmp/test_incremental_events_spark.py
```

This tests real Spark/HDFS behavior using a local Spark executor; it does not
claim distributed executor or full-DAG validation. The normal refresh commands
above exercise the existing standalone Spark cluster through Airflow.

## Verified on 4 December 2026

Both real Airflow runs completed successfully through the standalone Spark
cluster, HDFS/Hive and PostgreSQL:

| Mode | Snapshot | Input events in this run | Committed partition 0 offset | Fact bookings |
|---|---|---|---|---|
| full | `20261204T181451382088Z` | 54,323 | 54,322 | 55,323 |
| incremental | `20261204T182351005234Z` | 107 | 54,429 | 55,430 |

Full run: `analytics_35918fae8f18449e83477ed92eb9d148`.
Incremental run: `analytics_8d698ca8b1d148d3a0f2e7e3e4895a4c`.
The incremental publisher changed exactly 107 fact rows and zero dimension rows;
it did not rewrite the 55,323 existing facts. These continuously growing stream
totals describe these snapshots, not fixed expected future counts.

An independent PostgreSQL readback matched the manifest and refresh audit to
the authoritative checkpoint, confirmed 55,430 facts and 55,430 distinct keys,
13,648 cancellations and collected synthetic fares of 46,483,200.00 EGP. The
committed offset increase was exactly 107, matching the incremental input count.
The incremental snapshot's parent was the successful full snapshot.

The first full build attempt failed because the initial candidate state path
was directly under root-owned `/data`. No publication or checkpoint advancement
occurred. The implementation now uses the Airflow-owned streaming project
directory and checks access before scanning history; the same DAG's automatic
retry then succeeded. No broad HDFS permission changes were needed.

Five isolated PostgreSQL integration tests passed, as did the bounded
Spark/HDFS offset/cancellation/partition/replay test. The 18 other component
tests passed in the local environment (PostgreSQL tests were explicitly skipped
there and were run successfully in the container instead). Python compilation,
Airflow DAG import, local Markdown link targets, `pip check` and
`git diff --check` passed. Power BI Desktop Refresh was not performed as part
of this change; its CSV inputs now contain the successful incremental snapshot.
