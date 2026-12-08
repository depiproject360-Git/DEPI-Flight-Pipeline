# DEPI Flight Data Pipeline

For the on-demand Azure student-credit demo, see the
[Azure deployment guide](deployment/azure/README.md). The public portal and full
seven-task cloud analytics DAG were verified on 7 December 2026.

For initiative submission, see the [current architecture documentation](docs/architecture/README.md)
with the six-member workstream allocation, Azure/Power BI integration and operating
handover. The public source mirror includes deployment tools but excludes credentials
and runtime databases.

Public source mirror: [DEPI-Flight-Pipeline](https://github.com/depiproject360-Git/DEPI-Flight-Pipeline).
It contains only the flight project; public viewing does not expose the running
local services or grant write access. See [source synchronization](scripts/README.md#public-github-synchronization).

For one-click reopening of Docker services, Talend, Power BI, VS Code and project
web pages, double-click [`open_rahhal_project.cmd`](../open_rahhal_project.cmd).
See [launcher instructions](scripts/README.md) for saved settings, dependency
checks and the optional analytics refresh. Opening Desktop alone does not refresh data.

See the [Arabic code walkthrough v03](docs/code_walkthrough_v03_ar.md) for
the source map, function explanations, data contracts, component connections,
Talend/Power BI integration, run commands and troubleshooting.

Use the [v03 project and team document pack](docs/deliverables/v03/README.md)
for the latest review, tool explanations, six member briefs and scale evidence.

The [v03 distributed scale workload](docs/big_data_v03.md) adds partitioned
HDFS Parquet, latest-event deduplication, Hive tables and persisted readback
checks. Its validated Gold aggregates now feed the existing Power BI report's
Big Data scale page through a bounded CSV serving snapshot.

## Team onboarding and development

Analytics supports explicit `full` and `incremental` refresh modes without dbt.
See [load modes and checkpoint recovery](docs/analytics_load_modes.md) for commands,
source boundaries, transactional upserts and validation.

For the defense, use the [updated v0.2 project explanation and six member briefs](presentations/README.md), with the [current readiness review](docs/defense_readiness_20261126.md). Earlier dated manuals describe their historical scope.

For the defense, use the [updated v0.2 project explanation and six member briefs](presentations/README.md), with the [current readiness review](docs/defense_readiness_20261126.md). Earlier dated manuals describe their historical scope.

Start with the current [Arabic team handbook](docs/team_handbook_ar.md): project
architecture, Windows/Docker prerequisites, offline versus Git setup, frontend
and backend changes, Talend/Power BI, verification and contribution workflow.
Share the [PDF](docs/deliverables/flight_team_handbook_ar.pdf) or edit the
[Word version](docs/deliverables/flight_team_handbook_ar.docx).

## End-user booking interface

Open [Rahhal bookings](http://localhost:8090) after starting the stack. The
[booking portal](booking_portal/README.md) supports synthetic flight selection,
durable booking creation, retry protection, status/search filters and cancellation.
Its PostgreSQL outbox sends real events through the existing Kafka/HDFS/Hive/Spark
path. The analytical report remains a separately refreshed snapshot.
See the [backend/frontend review](docs/booking_portal_review_20261125.md).

A local flight data project with batch and continuous streaming paths. Airflow
loads six synthetic CSV files from HDFS into Hive. A synthetic booking producer
sends JSON events to Kafka; Spark Structured Streaming writes them to HDFS as
Parquet, and the same Airflow DAG registers `flight_data.booking_events` for SQL
queries. See the [Kafka and streaming guide](docs/kafka_streaming.md).

An [analytics extension](docs/analytics_integration.md) adds external daily
weather, reference booking ETL, a booking star schema, transactional PostgreSQL
publication and an editable [Power BI project](powerbi/README.md). All six DAG
tasks and an independent PostgreSQL readback passed; the guide records the saved
snapshot and the successful local Power BI Desktop refresh/page review. [Talend import files and the runnable Java ETL](talend/README.md)
are included; Studio import, execution and standalone Windows export were verified
on 25 November 2026. Airflow now uses that exported job; see the Talend guide for
the required local export before starting a fresh clone.

## Requirements

To transfer the existing local project offline, use the separately built
portable ZIP and its [portable delivery guide](portable/README.md). The source
templates in `portable/` alone do not contain the Docker images or saved volumes.

For preserving state and reopening after a Windows restart, see
[saved state and resume instructions](docs/saved_state.md). Double-click
`resume_flight_project.cmd` to resume the existing local installation.

Published Docker ports bind to `127.0.0.1` for this local demonstration. Open the
interfaces on the same computer; container-to-container traffic uses the Compose
network. The bundled demonstration credentials are not for a public deployment.

- Windows 10/11 with WSL 2 enabled
- Docker Desktop, running with the Linux containers backend
- Visual Studio Code (optional, for editing and viewing the project)
- At least 8 GB of available RAM recommended for the containers

## Open in VS Code

1. Clone this repository and open its `depi_flight_pipeline` folder (or extract a supplied project ZIP).
2. In VS Code, select **File → Open Folder** and choose that `depi_flight_pipeline` folder.
3. Open the VS Code terminal at the project root.

## Start the services

From the project root on Windows, the helper builds the Airflow dependencies,
starts Compose services including Kafka, the continuous consumer and producer,
waits for a live HDFS DataNode, and uploads the samples:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_flight_pipeline.ps1
```

For subsequent starts with the already-built local images (including when Docker
Hub is unavailable), use the same command with `-SkipBuild`. This does not install
missing images or rebuild changed Dockerfiles.

Docker Desktop must already be running with its Linux engine. Airflow, Java,
PySpark, and the Spark Airflow provider are installed inside the image; do not
install Airflow into the Windows Python environment. The helper also finds a
per-user Docker Desktop installation when Docker is missing from the terminal PATH.
It stops on failed Docker commands. Start-up and CSV upload alone do not verify
the pipeline; trigger the DAG and check its output as described below.

The `hive-storage-init` service prepares the Hive metadata volume for its service
user and copies Hive/Hadoop client jars from the downloaded Hive image to a named
volume. Spark reads these jars locally, so DAG execution does not need Maven
downloads. Metastore initialization checks for an existing schema on restart.
The Compose network has a DNS-compatible name without underscores because the
Hive client canonicalizes its Thrift hostname. The HDFS warehouse belongs to
the `airflow` demo writer; it is not made world-writable.

In the terminal, run:

```powershell
cd airflow
docker compose up -d --build
```

On the first run, Docker downloads the service images and builds the Airflow image. This can take several minutes.

## Query PostgreSQL from VS Code

Install SQLTools (`mtxr.sqltools`) and its PostgreSQL driver
(`mtxr.sqltools-driver-pg`). Open the repository workspace and select SQLTools
in the sidebar. The workspace provides **Rahhal - Bookings** (`flight_portal`)
and **Rahhal - Analytics** (`flight_analytics`) connections at `127.0.0.1:5432`,
using the local demo user `airflow`. Enter the existing Compose demo password
when prompted; connection profiles do not store passwords.

The Compose PostgreSQL port is published only on localhost. On an existing
installation, apply the mapping from `airflow/` with
`docker compose up -d --no-deps --no-build --wait postgres`. This recreates the
database container using its existing named data volume. Existing databases
must already have been initialized by the portal and analytics workflows.

Open [booking queries](sql/inspect_bookings.sql) or
[analytics queries](sql/inspect_analytics.sql), select the matching SQLTools
connection, then run the selected query. These PostgreSQL scripts only read
tables and counts; no extra Python packages or input files are required.
Connection validation: test TCP port 5432, then run `SELECT current_database(),
current_user;` and the table-list query in each script. This verifies database
access, not a complete pipeline run. Analytics reflects its last separate refresh.

## Copy the sample CSV files to HDFS

After the containers are up, open another terminal at the project root and run:

```powershell
.\scripts\load_data_to_hdfs.ps1
```

The script copies the included sample files into `/data/flight_bookings` in HDFS. To check that the files arrived:

```powershell
cd airflow
docker compose exec namenode hdfs dfs -ls /data/flight_bookings
```

## Run the pipeline

1. Open Airflow at [http://localhost:8080](http://localhost:8080).
2. Sign in with username `airflow` and password `airflow`.
3. Enable the `hdfs_to_hive_batch_pipeline` DAG if it is paused.
4. Select the DAG and click **Trigger DAG**.
5. Open the task log for `load_flight_tables`. The job creates these Hive tables: `airport`, `date`, `flight`, `passenger`, `ticket`, and `weather`.
6. The next task, `register_streamed_bookings`, registers the external table
   `flight_data.booking_events` over committed streaming files. It reports total,
   valid and invalid event counts without rewriting the streaming output.

The DAG runs in Airflow's scheduler container and submits work to Spark. Spark uses the Hive Metastore for table metadata and HDFS for both the input CSVs and the table warehouse.

For a separate readback check of the bundled samples, run from `airflow/` after
the DAG succeeds:

```powershell
docker compose exec -T airflow-scheduler spark-submit --master spark://spark-master:7077 --conf spark.driver.host=airflow-scheduler --conf spark.driver.bindAddress=0.0.0.0 --conf spark.cores.max=1 --conf spark.hadoop.fs.defaultFS=hdfs://namenode:9000 --conf spark.hadoop.hive.metastore.uris=thrift://hive-metastore:9083 --conf spark.sql.hive.metastore.version=3.1.3 --conf spark.sql.hive.metastore.jars=path --conf "spark.sql.hive.metastore.jars.path=file:///opt/hive-client/*.jar" /opt/airflow/spark_apps/validate_hive_tables.py
```

Expected output: `VERIFIED` for all six tables with four rows each. The check
reads stored Hive tables and checks column names and sample counts; it does not
validate a complete booking star schema or streaming integration.

To validate streaming, including buffering during consumer downtime and recovery
from its checkpoint, run this from the project root while services are running:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\validate_streaming.ps1
```

The check sends 10 synthetic events with a unique run ID, runs the six-task DAG,
checks the stored events, briefly stops the consumer, sends 5 more, resumes the
consumer and checks for exactly 15 valid events with distinct event IDs and
Kafka offsets. It leaves the consumer running and does not delete checkpoints.

## Service pages

- Airflow: [http://localhost:8080](http://localhost:8080)
- HDFS NameNode: [http://localhost:9870](http://localhost:9870)
- Spark Master: [http://localhost:8081](http://localhost:8081)
- Spark Worker: [http://localhost:8082](http://localhost:8082)
- Hive Metastore Thrift endpoint: `thrift://localhost:9083`
- Kafka from Windows: `localhost:19092`; inside Docker: `kafka:9092` (not a web page)

## Stop the services

From the `airflow` folder:

```powershell
docker compose down
```

To also delete the local HDFS files, Airflow database, and Hive metadata, run `docker compose down -v`. This removes the project's saved container data.

## Included files

- `airflow/`: Airflow DAG, Dockerfile, and Docker Compose configuration
- `spark_apps/batch_process_hive.py`: PySpark batch job
- `config/`: Hadoop and Hive Metastore configuration
- `data/`: small, synthetic sample CSV files for the six tables
- `scripts/`: PowerShell and Bash scripts that load CSVs into HDFS
- `producers/producer.py`: acknowledged synthetic Kafka booking producer
- `spark_apps/reciever.py`: continuous Kafka to HDFS consumer, retaining its legacy filename
- `spark_apps/booking_events.py` and `register_booking_events.py`: shared event schema and external Hive table
- `streaming/`: Kafka Python client and pinned Spark connector image dependencies

## Notes

- [Arabic analytics integration update with execution results (PDF)](docs/deliverables/flight_analytics_addendum_ar.pdf)
- [Editable Arabic analytics integration update (Word)](docs/deliverables/flight_analytics_addendum_ar.docx)

- [Complete Arabic project manual for setup, operation and defense (Word)](docs/deliverables/flight_project_manual_ar.docx)
- [Complete Arabic project manual for reading and printing (PDF)](docs/deliverables/flight%20project%20manual%20arabic.pdf)

- [Kafka and streaming operation and validation](docs/kafka_streaming.md)

- [Verified Docker setup and runtime results, 23 November 2026](docs/docker_runtime_validation_20261123.md)

- [Arabic project review against the supplied specification](docs/project_review_ar.md)
- [Arabic presentation scripts for the six team members](presentations/README.md)

- The CSV files are synthetic examples for learning and demonstration, not real passenger data.
- The project is configured for local development. Do not use the sample Airflow password or this single-node HDFS setup in production.

- [Full runtime verification with the Studio-exported Talend job, 25 November 2026](docs/full_runtime_validation_20261125.md)

## دليل الأدوات والتشغيل من قرص D

[شرح المشروع والأدوات وأسباب اختيارها](docs/project_tools_and_portability_ar.md) — [PDF](docs/deliverables/flight_project_tools_and_portability_ar.pdf) و[Word](docs/deliverables/flight_project_tools_and_portability_ar.docx). راجع [نتائج فحص النقل بتاريخ 27 نوفمبر](docs/portability_review_20261127.md) قبل توزيع الحزمة.

## Payment lifecycle scale extension

The portal now supports a local Card/Cash payment sandbox with transaction,
CSRF/session, ownership and signed-notification checks. See
[booking and payment setup](booking_portal/README.md).
The separate [payment Big Data benchmark](docs/payment_big_data.md) validated
1,000,000 synthetic bookings and 2,250,000 lifecycle-event rows on Spark/HDFS;
its bounded Gold CSV is ready for a separate Power BI import. This is a measured
local distributed batch workload, not live bank processing or Kafka throughput.

## International bookings

See [global synthetic booking contracts](docs/global_bookings.md): 104 international route patterns, 20 countries, origin-local timezones, route-priced portal bookings, 1,000 Talend references and the separate five-million-booking HDFS workload.
