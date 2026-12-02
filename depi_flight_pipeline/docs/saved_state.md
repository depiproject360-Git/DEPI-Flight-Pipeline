# Saved state and restarting Windows

## Restart checkpoint: 30 November 2026

The current work includes the v03 million-booking Spark run and its separate
Power BI scale page, plus the Egyptian Arabic documentation in
[`egyptian_ar_v03`](egyptian_ar_v03/README.md), with seven Word and seven PDF
files. The latest validated synthetic scale run is `scale_v03_20261129c`.
The last operational analytics snapshot and scale snapshot are retained in
`outputs/analytics`; Desktop Refresh remains a separate action.

On this computer, the new private restart backup is located at
`D:\DEPI_Backups\flight_restart_20261130`. Consult its `runtime_manifest.json`
and `RESTORE.md` for inventory, hashes, verification results and recovery.
The backup includes six stopped Docker volume archives, saved flight files,
the real imported Studio workspace, and a source/history archive. It does not
include installed applications, Docker image binaries or unsaved editor buffers.
The two GitHub repositories receive the committed feature branch; local runtime
data and machine settings stay in the private backup.

For one-click reopening, double-click
[`open_saved_flight_project.cmd`](../open_saved_flight_project.cmd). It resumes
the backend first, then opens the saved VS Code workspace, `FlightAnalytics.pbip`
and the original `DEPI_FLIGHT_V03` Studio workspace. If Power BI or Studio is
already running, the launcher leaves that session open. The older
[`resume_flight_project.cmd`](../resume_flight_project.cmd) continues to resume
only backend services and the portal.

The actual Studio workspace is on D, rather than the preparation-only
`outputs/talend_workspace` folder. Exact local paths are recorded in ignored
`outputs/local_desktop_paths.json` and included in the private backup. Keep that
file when restarting on this computer. Validate paths without opening programs:

```powershell
powershell.exe -NoProfile -File depi_flight_pipeline/scripts/open_saved_workspaces.ps1 -CheckOnly
```

In Studio, keep `flight_reference_etl 0.1` and use **Save / Ctrl+S**. **Save As**
creates a different job and is unnecessary for resuming. Avoid regenerating the
Studio import or the Power BI model to reopen existing work. The launcher does
not promise to restore every window position or uncommitted editor buffer.

The project uses saved files and Docker named volumes, rather than container
writable layers, for its important state:

| Component | Persistent state |
|---|---|
| Booking portal | PostgreSQL flight_portal database: bookings, inventory and outbox |
| Airflow | PostgreSQL airflow database: runs, task state, connections and pause state; DAGs/scripts on the host |
| Kafka | kafka-data volume; configured retention is 24 hours / 64 MiB, not unlimited history |
| Spark streaming | HDFS data plus the existing streaming checkpoint on the HDFS volumes |
| Hive | hive-metastore-data and HDFS warehouse volumes |
| Power BI | powerbi/FlightAnalytics.pbip and its Report/SemanticModel folders; imported CSV snapshots in outputs/analytics |
| Talend runtime | outputs/talend_build and outputs/flight_reference_etl_0.1.zip |
| Talend Studio | The original Studio workspace selected by the user, including its DEPI_FLIGHT project; separate from the runtime export |
| Interface language | The same browser profile's localStorage on the same localhost:8090 origin |

Save Power BI and Talend edits with Ctrl+S before closing their windows. On
25 November 2026 the user confirmed saving the open Power BI report. Studio
was not running during the saved-workspace backup. Opening an exported jar does
not replace the editable Studio workspace. Do not regenerate the Power BI
project when reopening, because that would overwrite manual report changes.

## Resume

Double-click `resume_flight_project.cmd` in the component root. The launcher
starts the existing Docker Desktop installation if needed, waits for the engine,
then resumes the same Compose project without rebuilding/pulling images,
fetching weather, reimporting reference CSVs or regenerating Power BI/Talend.
It reuses recorded weather when available. Services with restart policies also
restart with Docker; Compose additionally handles ordering and completed init
services. A local startup shortcut is installed for the current Windows user so
this resume script also runs after sign-in, without opening browser windows.
It is specific to this computer and is not committed to Git.

Logs: `outputs/resume_flight_project.log`. A new computer still requires the
documented Docker images, Studio export, prerequisites and restored data. The
launcher reports missing dependencies instead of creating replacement data.

Power BI Desktop and Talend Studio remain separate desktop programs: reopen
the saved PBIP and the same Studio workspace. The launcher resumes backend
services; it does not recreate unsaved editor buffers or reopen desktop windows.

Use a normal Windows shutdown. Do not remove Docker volumes, use factory reset,
or run `docker compose down -v` when retaining data. Kafka retention and the
continuously running sample producer mean event counts can change after resume;
historical analytical landing data is retained in HDFS. This is persistence,
not a freeze of the live simulation.

The local backup includes publishable repository source/history, flight runtime
files, six stopped Docker volumes, and a separate archive of the real Talend
workspace and Studio INI settings. Installed applications and Python environments
can be reinstalled; they are not a full operating-system image. Archive checksums
verify saved bytes; a physical reboot/full disaster-recovery restore was not run.
