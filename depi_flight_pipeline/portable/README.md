# Offline Windows flight-project delivery

This directory contains the source templates for the delivered portable ZIP.
It is not itself an installed bundle: `START_PROJECT.cmd` requires the generated
manifest, recorded Docker images, six volume archives and `project/` tree.
Large runtime payloads stay in ignored local release storage, not Git.

The release targets a Linux x86_64 Docker engine on supported Windows x64.
Docker Desktop/WSL must be installed and initialized separately. Allocate at
least 8 GB to Docker; 16 GB host RAM and 30 GB additional Docker disk space are
recommended for this stack. Power BI Desktop is needed only for the PBIP UI;
Talend Studio/JDK 11 is needed only for Studio editing. Neither is needed to
execute the exported Talend job inside Airflow. See official prerequisite links
in `README_FIRST.html`.

## Payload and installation contract

- The source project, native saved TMDL/PBIR report, seed data, recorded weather,
  analytics CSVs, Airflow logs and runnable Studio job/libraries are included.
- Linux/amd64 image IDs, layers/runtime configuration and all saved file sizes/SHA-256 hashes are recorded. Layer/configuration checks support Docker stores that expose different index/config IDs for the same image.
- PostgreSQL, HDFS NameNode/DataNode, Hive metadata/client jars and Kafka volumes
  are captured with source services stopped and tar readability verified.
- First installation checks hashes, loads the recorded images and restores only
  new, labelled volumes. Existing unrelated volumes or conflicting image tags
  cause refusal; the installer does not reset/delete existing projects.
- A receipt binds the package, installation ID and engine ID. Subsequent starts
  reuse current databases/checkpoints and do not overwrite them with the release
  snapshot. Runtime Compose paths and Power BI/Talend contexts are rebased.
- Compose has no build entries; startup uses `--no-build --pull never`. Recorded
  weather enables an offline analytics run. A fresh weather acquisition still
  needs internet. All exposed ports remain localhost-only.

`Dockerfile.cache` adds precompiled Python provider bytecode to the existing
Airflow image, avoiding repeated source compilation in fresh containers.
Portable webserver startup has a 900-second initial grace period; Compose waits
up to 1800 seconds. This addresses an observed first-start readiness failure;
it does not suppress a real runtime error.

## User entry points

Extract the ZIP fully, read `README_FIRST.html`, then run `START_PROJECT.cmd`.
For a D-drive installation, use a local folder such as `D:\DEPI_Flight_Project`.
Host bind paths, the Power BI AnalyticsFolder and Talend contexts are rebased
from the actual extraction folder; no `C:\DEPI` folder is required. UTF-8 JSON
reading preserves Arabic paths when restarting or relocating the installation.
Leave about 50 GB free for archive/extraction, Docker storage and working data.
Placing the project on D does not automatically move Docker's own virtual disk.
Use `REFRESH_ANALYTICS.cmd` for all six DAG tasks, then `OPEN_POWER_BI.cmd` and
Desktop Refresh. `STOP_PROJECT.cmd` retains volumes. `VERIFY_PACKAGE.cmd` checks
the pristine bundle before first installation; edited files naturally change
afterward. Application/browser language selection is saved in that browser's
profile rather than distributed in the ZIP.

The ZIP is a point-in-time release. Copying it again restores that snapshot;
later bookings require a new export/backup. Desktop programs, Windows, Docker,
virtualization setup and unsaved editor buffers are not embedded installations.
This remains a synthetic local educational application, with simulated payment.

## Release validation

The release was restored into six isolated volumes under a separate Compose
project, from a relocated folder containing spaces, Arabic and an ampersand.
The booking UI/API, Kafka acknowledgement, duplicate-request handling,
confirmation/cancellation and retained data on repeated startup passed. All six
Airflow DAG tasks succeeded and the analytical snapshot contained both test
bookings with their expected statuses. HDFS reported no missing/corrupt blocks.
The cached Airflow image booted healthy. Image archive gzip CRC/TAR/tag checks,
image layer/configuration comparisons and unrelated-volume refusal passed.
Test bookings belong only to the isolated test volumes, not the release snapshot.
A physical second PC has not been tested; prerequisites and hardware still apply.

The 27 November review also exercised the actual launcher rebasing block on two
D-drive paths, including spaces, Arabic and an ampersand. See the release's
`project/docs/portability_review_20261127.md` for the exact snapshot and current checks;
earlier restore-test results above are historical evidence, not a new physical-PC test.
