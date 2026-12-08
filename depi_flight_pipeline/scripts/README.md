# Flight project desktop launcher

`refresh_flight_analytics.ps1 -Mode full` rebuilds the analytics baseline;
`-Mode incremental` consumes new landed events and upserts analytics against
the last successful checkpoint. See [load modes](../docs/analytics_load_modes.md)
for dependencies, input contracts, commands, validation and recovery limits.

## Private cold snapshot

For reusable full/incremental data backups, use
`backup_flight_data.ps1 -Mode full` or `-Mode incremental`. It waits for active
analytics, captures cold Docker volumes and local data with chunk deduplication,
and resumes the previously active services. See [data backups](../docs/data_backups.md)
for scope, verification, offline reconstruction, dependencies and tests.
The dated script below remains unchanged for its original delivery snapshot.

`backup_flight_state.py` is the dated 3 December delivery backup. It requires
Python 3.12 standard library, Docker CLI, the existing configured volumes and
Windows PowerShell. Wait for analytics to finish, then run from the repository:

```powershell
.\.venv\Scripts\python.exe depi_flight_pipeline/scripts/backup_flight_state.py
```

It stops the stack, archives the PostgreSQL, HDFS NameNode/DataNode, Kafka and
Hive metastore volumes, reads every tar payload, checks gzip CRC and records
SHA-256 hashes. Local analytics exports, Talend standalone build and private
settings are copied too. It resumes the saved stack in `finally`, including on
failure. Target: ignored `.local-backups/flight_global_20261203/runtime`; an
existing target is refused. This folder may contain secrets and stays local.
Installed applications/images, the live Studio workspace and rebuildable Hive
client JARs are outside this snapshot. Run root `scripts/backup_workspace.py`
separately for the source ZIP and Git bundle. No restore or volume deletion is
performed. A cold snapshot is not a tested disaster-recovery restore.

### Incident replay verification

`validate_stream_recovery.py` is a one-off Spark check for the 2 December disk
incident. It requires the saved `outputs/analytics/stream_recovery_20261202.json`
audit (Kafka bounds and replay start), `recovery_paths_20261203.json` (a JSON list
of replayed HDFS Parquet paths), and those persisted files with `kafka_partition`,
`kafka_offset` and `is_valid` columns. It does not move files or modify Kafka.
From `airflow/`, using the existing Spark-enabled scheduler image:

```powershell
docker compose exec -T airflow-scheduler spark-submit --master spark://spark-master:7077 --conf spark.driver.host=airflow-scheduler --conf spark.driver.bindAddress=0.0.0.0 --conf spark.cores.max=1 --conf spark.executor.memory=512m /opt/airflow/scripts/validate_stream_recovery.py
```

The check reads only the named replay files, requires the exact retained offset
set without duplicates and valid events, then writes PASS into the local audit.
The actual 94-offset readback is recorded in
[delivery evidence](../docs/global_stream_recovery_20261203.json). These private
runtime inputs are not supplied in a fresh source clone.

Maintained for the DEPI flight team. `open_project.ps1` resumes the saved local
installation and opens its tools with Windows PowerShell 5.1. It needs the
existing Docker Desktop installation/images/volumes, Talend Studio with its
supported JDK and saved workspace, Power BI Desktop, and VS Code on PATH.
There are no new Python or PowerShell module dependencies.

## One command

Double-click [`open_rahhal_project.cmd`](../../open_rahhal_project.cmd) in the
repository root. The existing [`open_saved_flight_project.cmd`](../open_saved_flight_project.cmd)
uses the same launcher. Both accept PowerShell switches:

```powershell
.\open_rahhal_project.cmd -CheckOnly
.\open_rahhal_project.cmd
.\open_rahhal_project.cmd -RefreshAnalytics
.\open_rahhal_project.cmd -VerifyPowerBI
.\open_rahhal_project.cmd -SkipBrowser
```

- Default: open Docker Desktop, the saved VS Code workspace, Talend workspace
  and Power BI report immediately. Resume and wait for the existing Compose
  services, check the open Power BI model against the latest exports, then open
  the portal, Airflow, Spark Master and HDFS web interfaces.
- `-CheckOnly`: check desktop paths, Docker CLI and saved runtime dependencies
  without launching applications or starting containers. This does not validate
  pipeline execution or report refresh.
- `-RefreshAnalytics`: after backend readiness, run and wait for the existing
  six-task Airflow refresh. This executes the saved
  Talend export and Spark publication; accumulated history can take tens of minutes.
- `-VerifyPowerBI`: require the imported model to match the latest exports;
  missing/stale models make the launcher return a failure after opening the tools.
  Default startup reports this condition as a warning so a report that is still
  opening can finish loading. Refresh in Desktop and rerun the standalone check.
- `-SkipBrowser`: omit browser tabs. Background worker tools such as Kafka,
  Hive and Spark are Compose services; they do not need individual desktop windows.

Local machine paths remain in ignored `outputs/local_desktop_paths.json`:
`studio_exe`, `jdk_home`, `studio_workspace`. The workspace must contain
`DEPI_FLIGHT_V03/process/flight_reference_etl_0.1.item`. Keep this file and the
original workspace when restarting Windows. Do not reimport the job each time.
Optional `docker_desktop_exe`, `powerbi_exe` and `vscode_exe` select installed
applications. Otherwise common installation paths are detected, with `code` on
PATH preferred for VS Code. Existing configured paths must exist.
On a new computer, copy `scripts/local_desktop_paths.example.json` to
`outputs/local_desktop_paths.json` and replace its example paths with actual
installations. The launcher opens the repository folder in VS Code when the
original team's multi-component workspace file is absent.
An already-running installation of the configured Studio and an existing
FlightAnalytics window are reused. Other Power BI reports do not suppress opening
FlightAnalytics. The launcher does not close or overwrite existing sessions.

## Saved settings versus refreshed data

Talend retains the editable job, contexts and editor state in its workspace;
save edits with Ctrl+S before closing. Studio may still show its own project
selection or license dialog. The launcher does not accept licenses or change
application startup preferences. It supplies the existing workspace and JDK.

**No Studio Run is needed on ordinary startup.** Airflow executes the previously
exported standalone job from `outputs/talend_build`; editing the Studio job
requires a new standalone export as explained in [Talend setup](../talend/README.md).
Studio's validation output is separate from the CSV snapshot consumed by Power BI.

Power BI reopens the saved PBIP and imported cache. After `-RefreshAnalytics`
reports PASS, use **Home > Refresh > Schema and data**, then **Save**, to import
the new CSV snapshot. This launcher does not automate Desktop UI or claim that
opening the report refreshes it. It does not rebuild the model, clear checkpoints,
delete data, or create a new workspace. The million-row scale benchmarks are
separate explicit runs and are not repeated on startup.

Errors identify the failed step and return a nonzero exit code; desktop tools
are still attempted if another step fails. A mutex prevents simultaneous launcher
runs. Backend details are logged to `outputs/resume_flight_project.log`.
The complete startup transcript is `outputs/open_project.log`.

## Verify the latest Power BI import

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File depi_flight_pipeline/scripts/verify_powerbi_refresh.ps1
```

The read-only verifier uses the ADOMD client bundled with the installed Windows
Power BI Desktop. It discovers local Desktop engine ports, checks the loaded
`AnalyticsFolder` parameter points to this project's exports, then queries DAX.
No additional PowerShell modules or Python packages are needed. Classic Desktop
must be open with `FlightAnalytics.pbip`; no cloud login is required.

Inputs are the latest operational `manifest.json` and its CSV checksums, the
prepared international CSV, the global Gold CSV and its own PASS run evidence.
It reconciles operational rows/cancellations/collections, international reference
count, global bookings/groups/collections/refunds/cancellations/routes/countries
and run ID. A snapshot changed during verification is rejected. Multiple models
bound to the same folder are ambiguous; pass `-Port <local engine port>` to select
one. `-AllowNotReady` writes a warning rather than failing when a model is not
ready or stale. Results are saved to ignored `outputs/powerbi_refresh_status.json`.

This does not refresh or save Desktop, run a new scale benchmark or modify its
model. After a new backend publication use Desktop Refresh, then run this check.
The 4 December live-model check matched snapshot `20261204T115910350177Z`,
50,865 operational bookings and the validated five-million global run. The
Global Bookings page rendered 5M bookings and 8.0% cancellations.

Validation: parse the three launcher PowerShell files, run `-CheckOnly` on the
configured Windows installation, then run the launcher against the saved stack.
Successful launch/path checks are separate from DAG, Talend and Power BI validation.

## Public GitHub synchronization

`publish_github.py` mirrors saved, nonignored `depi_flight_pipeline/` files and
`open_rahhal_project.cmd`, `start srvr.cmd` and `shutdown srvr.cmd` into a separate public repository. It generates a root
README and ignore file. Source checkout history and index are untouched. Deletions
are mirrored too. Runtime outputs, local settings and credential files are excluded.
Recognizable token patterns are rejected, including inside ZIP/Office/JAR files.
This heuristic cannot detect arbitrary confidential content: keep it outside
publishable source paths. GitHub public access permits viewing and downloading,
without granting push access; the live portal is a separately protected Azure deployment.

Ignored `outputs/public_github_sync.json` selects `remote`, `github_user`, `gh_exe`,
`author_name`, `author_email`; no token is stored there. GitHub CLI uses the selected
account's existing credential store without switching the user's active account.
The isolated `outputs/github_publish` checkout uses nonforced pushes and a lock.
Divergent history or unfinished publication changes stop the run for review.

From the repository root:

```powershell
.\.venv\Scripts\python.exe depi_flight_pipeline/scripts/publish_github.py --scan-only
.\.venv\Scripts\python.exe depi_flight_pipeline/scripts/publish_github.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File depi_flight_pipeline/scripts/install_public_sync.ps1
```

The `DEPI_Flight_Public_Sync_<path hash>` task runs every five minutes and at sign-in,
while the user is signed in and the computer is awake. Internet and authorization
are required. Unsaved buffers are excluded. Status is recorded in
`outputs/public_github_sync_status.json`. The private backup task is unchanged.
Scheduled execution runs hidden; its activity log is `outputs/public_github_sync.log`.
Pause with `Disable-ScheduledTask -TaskName '<exact task name>'`.

Run `python -m unittest discover -s depi_flight_pipeline/tests -p test_public_sync.py -v`
for isolated scope/index/credential checks. Initial publication also requires
remote SHA and public access verification. It does not refresh Power BI.
