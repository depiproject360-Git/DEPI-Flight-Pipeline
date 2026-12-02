# Flight project release review — 25 November 2026

Scope: the flight booking frontend/API, PostgreSQL outbox, Kafka/Spark/HDFS/Hive,
Airflow, Talend and the Power BI source project. Independent media/video desktop
applications and course notebooks are retained in the repository, but their
complete user workflows were not re-audited in this flight release.

## Corrections

- Airflow's metadata connection now uses `AIRFLOW__DATABASE__SQL_ALCHEMY_CONN`
  rather than the deprecated CORE setting.
- Airflow's webserver health check allows a 300-second initial grace period.
  A real cold container start spent several minutes importing bundled providers;
  the earlier short check marked it unhealthy just before it began serving HTTP,
  preventing the dependent scheduler from starting.
- All published Docker ports bind to localhost. Internal Compose service names
  and traffic are unchanged; demonstration admin interfaces are no longer
  published on every host network interface.
- The repository homepage links to the flight component. Opening instructions
  cover a Git clone, and the Talend/Power BI guides identify fresh-machine
  requirements and local path/refresh behavior.

## Repeated verification

- Seven actual booking database/HTTP/outbox tests passed, covering locked
  capacity, retries, server fares, rollback, cancellation and delivery failure.
- Nine Java reference/weather contract checks passed.
- Three independent sales-pipeline integration checks passed.
- Backup utility suite: six passed, one skipped because Windows symbolic-link
  creation is unavailable for this account.
- Independent PostgreSQL readback reconciled confirmed booking
  `8000000000000000` and cancelled booking `8000000000000001` through the actual
  previously published analytical model.
- Twenty Python sources parsed, JavaScript syntax passed, thirty JSON/model
  definitions parsed, and 57 local documentation links resolved. Compose
  configuration, Python environment consistency and Git whitespace checks passed.

No rendered browser QA or new manual Power BI Desktop Refresh is claimed. The
local portal has simulated payment, synthetic identities/historical departures
and no per-user authentication. GitHub repository links share source code; they
do not host a running booking service. Fresh setup still needs the documented
Studio standalone export and Docker dependencies.

The repeated six-task DAG completed successfully as
`analytics_14fb8df8f285425996d645434d159131`, publishing snapshot
`20261125T112842700969Z`: 7905 bookings, 1893 cancelled, 1261400.00 synthetic EGP
collected and 7112 complete/weather-matched records. These are changing snapshot
counts for a continuously populated synthetic source, not fixed expected totals.

The repeated six-task DAG completed successfully as
`analytics_14fb8df8f285425996d645434d159131`, publishing snapshot
`20261125T112842700969Z`: 7905 bookings, 1893 cancelled, 1261400.00 synthetic EGP
collected and 7112 complete/weather-matched records. These are changing snapshot
counts for a continuously populated synthetic source, not fixed expected totals.

## Backup scope

The local release backup is under `.local-backups/full_project_20261125T112500Z/`.
The source archive includes the complete publishable repository and Git history.
The flight runtime archive includes local flight files, generated analytics,
Studio standalone export and logs. Separate tar archives contain all six stopped
Compose named volumes (PostgreSQL, HDFS, Hive metadata/client jars and Kafka).
Reproducible Python environments, installed Docker images/programs and Power BI
cache files are not part of the source snapshot. Local archives are not uploaded
to GitHub. CRC/tar readability and SHA-256 manifests check archive integrity;
an independent full disaster-recovery restore has not been performed.
