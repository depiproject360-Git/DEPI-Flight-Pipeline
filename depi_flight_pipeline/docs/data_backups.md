# Full and incremental flight data backups

Maintained for the DEPI flight team. `scripts/backup_flight_data.ps1` wraps
`scripts/backup_flight_data.py` using the repository Python 3.12 environment.
Only Python's standard library is required. Docker Desktop, Docker Compose,
the existing `postgres:14` image and configured business volumes must already
exist. PostgreSQL must be running and accepting connections.

## Run after analytics finishes

From `depi_flight_pipeline/` in a PowerShell terminal:

```powershell
# First backup: a complete baseline.
.\scripts\backup_flight_data.ps1 -Mode full

# Subsequent backups: new/changed file chunks plus deletion records.
.\scripts\backup_flight_data.ps1 -Mode incremental
```

These are **backup** modes, separate from `refresh_flight_analytics.ps1` load
modes. Choose one command per backup. The script waits up to 3,600 seconds for
running and queued `hdfs_to_hive_batch_pipeline` runs to finish; override with
`-WaitSeconds 7200`. It does not trigger another analytics refresh. If the wait
expires, no service is stopped and no backup is committed.

At maintenance entry it stops the scheduler, rechecks for an analytics race,
then stops the stack before reading data. If a run appeared during entry it
aborts and resumes services; retry after that run finishes. This prevents
capturing a partially updated pipeline. Other manual SQL/Spark writers should
not run against these volumes during maintenance.

**Services are unavailable during capture.** The script restarts exactly the
services that were running or restarting when maintenance began, including on
capture failure. Previously stopped services remain stopped. Restart requests
are checked, but PASS does not claim every application has passed its startup
health check. If a restart command fails, the new backup is not selected as
`LATEST`; inspect Docker service health and start the required services.

Default storage, outside Git:

```text
.local-backups/flight_data/
  objects/<sha256>             shared immutable data chunks
  snapshots/<snapshot_id>/    checksummed backup manifests
  LATEST                     last successfully captured/verified/resumed backup
  backup.lock                present only while an operation is active
```

Use `-StorePath` to choose another private backup directory. The store must be
outside the captured source paths. A store inside this repository must be under
`.local-backups/`; other internal paths are rejected. Copy the **entire store directory**, including
objects and manifests, when moving backups elsewhere. Settings may contain
secrets; keep this directory private and out of Git. No automatic pruning or
object deletion is implemented. After an interrupted process, remove a stale
`backup.lock` only after confirming no backup/verify/restore process is active.

## Included data and incremental behavior

The cold snapshot covers these existing `depi-flight-pipeline_` Docker volumes:

- `airflow-postgres`: application/analytics databases and Airflow metadata.
- `hdfs-namenode` and `hdfs-datanode`: HDFS namespace, data and checkpoints.
- `hive-metastore-data`: Hive metadata.
- `kafka-data`: Kafka topic data and broker state.

It also saves files under flight `data/`, `outputs/analytics/`,
`outputs/talend_build/`, `outputs/weather_input/`, desktop/sync settings and the
Airflow/booking portal `.env` files when present. Local file changes during a
read cause failure. Do not edit captured data/settings during backup. Local
empty directories are not recorded; local symlinks are rejected. Docker volume
file contents, directory/link entries, Unix owners/modes and tar/PAX metadata
are preserved. Installed tools, Docker images, repository source, the virtual
environment and the Studio workspace are excluded; preserve source with Git or
the separate workspace backup utility.

Full manifests contain every current entry without depending on an earlier
manifest. Incremental manifests reference their parent and record changed/new
entries and deleted paths. Files are split into 4 MiB SHA-256-addressed chunks;
only chunks not already in the store are written. An unchanged incremental
backup can write zero payload bytes. Deletions are applied when reconstructing
the selected snapshot, without modifying earlier snapshots.

Every capture still **reads all source files** and requires a cold stop. This
is content-deduplicated file backup, not PostgreSQL WAL/PITR, CDC, or a native
online incremental database backup. A full snapshot needs its manifest and
referenced objects; an incremental needs its parent chain too. Keep the object
pool intact even when starting a new full baseline.

Incomplete captures do not update `LATEST`. New objects from failed attempts
may remain unreferenced and can be reused later. A capture verified successfully
but followed by a restart failure may leave an unselected complete snapshot;
`LATEST` deliberately remains at the previous successful backup. The script
never deletes Docker volumes or overwrites a restore destination.

## Verify and reconstruct offline

From the flight directory, verification requires no Docker or running services:

```powershell
..\.venv\Scripts\python.exe .\scripts\backup_flight_data.py verify
```

Reconstruct the latest selected snapshot into a **new, nonexistent** directory:

```powershell
..\.venv\Scripts\python.exe .\scripts\backup_flight_data.py restore --destination ..\.local-backups\restored_flight_data
```

Select an earlier version with `--snapshot <snapshot_id>`. For a custom store,
place `--store <directory>` before `verify` or `restore`.

Output contains one `.tar` per business volume, `local_files/` and
`backup_manifest.json`. All parent manifests and object hashes are verified
before reconstruction. Archive reconstruction is staged in a marked
`.in_progress_<id>` directory and renamed only on success. No tar is extracted
onto the host and no running database or Docker volume is modified.

This provides recoverable volume archives and local files. Importing them into
replacement volumes, starting a compatible complete stack and validating the
applications is a separate recovery operation; do not overwrite live volumes.
Synthetic archive roundtrips do not establish disaster recovery of the saved
production/demo stack.

## Validation

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s depi_flight_pipeline/tests -p test_flight_data_backup.py -v
```

Seven isolated tests cover chunk reuse, full/incremental chains, unchanged
snapshots, deletions, historical reconstruction, tar metadata and symlinks,
local file recovery, corruption/missing objects/parents, locking, unsafe paths,
active-run timeouts, maintenance races, capture failure and restart failure.
Docker calls in maintenance tests are simulated; project services are untouched.

A separate optional eighth test creates only a synthetic UUID Docker volume,
captures actual GNU tar streams, changes one 4 MiB chunk, reconstructs both
versions and deletes only its own test volume:

```powershell
$env:FLIGHT_BACKUP_DOCKER_TEST = '1'
.\.venv\Scripts\python.exe -m unittest discover -s depi_flight_pipeline/tests -p test_flight_data_backup.py -v
Remove-Item Env:\FLIGHT_BACKUP_DOCKER_TEST
```

This requires access to Docker and the existing `postgres:14` image. It does
not stop the project or back up any business volume. See test output for actual
results; a skipped optional test is not Docker validation.

On 4 December 2026 all eight tests passed, including the actual isolated Docker
volume capture/reconstruction. The real project stack was not stopped and no
business-volume backup or live restore was run during this implementation.
