# Full flight runtime verification, 25 November 2026

## Verified complete DAG

All six tasks succeeded for `scheduled__2026-11-24T00:00:00+00:00` on
25 November 2026: load_flight_tables, register_streamed_bookings,
fetch_airport_weather, prepare_booking_reference, build_booking_mart,
publish_analytics. The Talend task log identifies the Studio-exported job,
four accepted bookings and exit code 0. This replaces the earlier handwritten
jar execution in the DAG; it is not merely a Studio or kernel readiness check.

Independent PostgreSQL readback of snapshot `20261125T080923945293Z` found:

| Source | Bookings | Cancelled | Collected synthetic EGP | Weather/detail matches |
|---|---:|---:|---:|---:|
| batch | 4 | 1 | 4700.00 | 4 |
| kafka | 5549 | 1324 | 845800.00 | 4756 |

These are dated snapshot counts; Kafka continues producing new events.
The publisher verified manifest checksums/counts, database constraints and totals.

## Environment issues and explicit operating mode

Docker Desktop was initially stopped. It was started and existing service/data
volumes were retained. A rebuild failed while resolving Docker Hub metadata
(`context deadline exceeded`); existing local images were used with `--no-build`.
All long-running services subsequently passed their configured health checks.

Open-Meteo was reachable from Windows but container TCP requests timed out.
Windows fetched 16 real airport/date weather rows at
`2026-11-25T08:04:46.368391+00:00`. Airflow explicitly reprocessed those saved raw
responses with the same request-URL, unit, missing-value and coverage checks.
Acquisition time is retained; output provenance records recorded_response_replay
and a distinct processing timestamp. This is not a successful direct API request
from Docker, and no fabricated fallback was used.

Use the flight component root for subsequent starts:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_flight_pipeline.ps1 -SkipBuild -ReplayWeather
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\refresh_flight_analytics.ps1
```

`-ReplayWeather` acquires fresh responses from Windows before configuring replay.
Omit it to restore direct API requests from Docker when networking is repaired.
A fresh clone needs a Studio export under outputs/ as described in
[the Talend guide](../talend/README.md); generated exports and weather are ignored.

## Checks and evidence

- Nine reference/weather tests passed, including preservation of acquisition time
  during replay and rejection of an incompatible request URL.
- Python and PowerShell syntax, Compose configuration, local documentation links
  and git diff whitespace checks passed.
- Local logs: outputs/full_startup_20261125.log (failed rebuild),
  outputs/compose_resume_20261125.log, outputs/hdfs_upload_20261125.log,
  outputs/full_pipeline_validation_20261125.log, and Airflow per-task logs.
- The Power BI report files remain available, but refreshing/rendering the new
  snapshot in Desktop has not been verified: the computer-use runtime failed to
  initialize with "failed to write kernel assets". After pipeline completion,
  open powerbi/FlightAnalytics.pbip and click Refresh manually. The earlier
  23 November Desktop validation applies to its older snapshot.

Kafka bounded recovery validation completed successfully as recorded below.

## Second complete run and final published snapshot

All six tasks also succeeded for
`stream_check_c20d65ef73734bb48686b73e4ea542d3`.
Snapshot `20261125T081359797363Z` was published at
`2026-11-25 08:14:27.13858+00`. Independent PostgreSQL readback matched the
manifest: 5612 bookings, 1332 cancelled, 852700.00 synthetic EGP collected and
4819 weather/detail matches. Source breakdown: batch=4 and kafka=5608.
The final five recovery-test messages, if delivered after this publication,
will be in the streaming landing table and require another analytics refresh to
appear in the serving snapshot; that lag is intentional batch publication.

## Kafka recovery PASS

`validate_streaming.ps1` exited 0 for
`stream_check_c20d65ef73734bb48686b73e4ea542d3`. Independent Hive readback first
found total=10, unique_events=10, unique_offsets=10, valid=10. The consumer was
stopped, five messages were acknowledged by Kafka, and it was restarted with the
existing checkpoint. Final readback found total=15, unique_events=15,
unique_offsets=15, valid=15. No data volumes or checkpoints were deleted.
The continuous consumer and producer were left running.
