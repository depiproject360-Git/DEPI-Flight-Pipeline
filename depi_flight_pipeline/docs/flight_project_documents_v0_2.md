# Flight Booking Data Engineering and Analytics

Flight Project Documents v0.2 — defense edition — 26 November 2026

## Overview and purpose

This local educational project connects a bilingual booking application to an end-to-end batch and streaming analytics pipeline. A booking is saved in PostgreSQL, delivered through a transactional outbox to Kafka, persisted by Spark Structured Streaming in HDFS, transformed through an Airflow workflow and published as a booking star schema. Power BI imports the validated CSV snapshot for analysis.

The project demonstrates a complete, reviewable data journey rather than a live airline service. Passengers, reference flights and payments are synthetic; historical reference departures are explicitly labelled. External weather is real recorded daily ERA5 reanalysis from Open-Meteo. No real payment, ticket issuance or airline availability is provided.

### Why this project

Flight bookings expose practical engineering problems in one coherent domain: reference relationships, event ordering, cancellation updates, delivery retries, data quality, enrichment and report freshness. A user-facing application makes those problems visible during a defense: the team can trace a booking from a request to a published analytical row. These are technical selection reasons; individual career motivations should be confirmed by each presenter.

### Team and presentation responsibilities

| Team member | Declared responsibility |
|---|---|
| Ahmed Mosaad | Team leadership, Kafka, ingestion and presentation |
| Rawan Wahby | Data preparation, SQL/data modeling and integration |
| Ahmed Sayed | Spark batch and streaming |
| Engy Abdelwahab | Airflow orchestration and Talend ETL |
| Fathy Ebrahim | Power BI visualization and analytical interpretation |
| Ebrahim Nawara | Documentation, evidence and written handover |

Names and role families follow page 10 of the supplied v0.1 PDF. This matrix assigns defense coverage; it is not a file-authorship audit. Rawan and Engy share Talend/integration context, and each should describe the work they can substantiate.

### Reading route

The following pages cover architecture, source/model contracts, the booking API, orchestration, reporting, setup, validation, tool selection and the changes from v0.1. The Arabic team handbook supplies detailed workstation instructions. Six separate Arabic member briefs provide rehearsal scripts, demos and questions.

---

## Architecture and data flow

```text
Browser in Arabic or English
  -> Python booking API -> PostgreSQL bookings and outbox
  -> acknowledged Kafka events in flight_bookings
  -> Spark Structured Streaming -> HDFS Parquet + checkpoint

Synthetic CSV references -> HDFS -> Hive reference tables
Open-Meteo recorded daily weather -----------+
Talend prepared booking reference ----------+
Kafka landing registered in Hive -----------+
  -> Spark booking mart -> PostgreSQL analytics + CSV
  -> Power BI import and explicit Desktop Refresh
```

### Storage and processing responsibilities

PostgreSQL stores operational bookings/outbox, Airflow metadata and the analytical serving database in separate logical databases. HDFS stores reference inputs, streaming Parquet and checkpoints; Hive Metastore registers table metadata. Spark reads and transforms the stored data. Airflow schedules finite analytical tasks while Compose manages the long-running Kafka producer and streaming consumer.

The operational API responds after committing its database transaction. The dispatcher then retries delivery to Kafka with broker acknowledgements. Kafka acknowledgement establishes broker delivery, not completion of the mart or Power BI refresh. Every stage has a different freshness boundary.

### Interpretation of processing layers

Bronze, Silver and Gold are useful conceptual labels: retained inputs/landing, validated reference preparation and the analytical star. They do not imply three fully independent, transactionally versioned lakehouse layers. The implementation uses explicit HDFS locations, prepared files and a published snapshot.

| Boundary | Persisted evidence |
|---|---|
| API acceptance | PostgreSQL booking and outbox transaction |
| Event delivery | Kafka ACK and outbox delivery state |
| Stream processing | Parquet files, event IDs and Kafka offsets |
| Workflow | Airflow run_id and six task states/logs |
| Publication | Manifest, checksums, counts and PostgreSQL constraints |
| BI consumption | Desktop refresh and inspected report pages |

This is a single-node local deployment. Docker packages dependencies and restores a recorded environment; it does not establish production availability, horizontal scaling or multi-million-record performance.

---

## Data sources and star schema

### Actual source scope

The six original reference files airport, date, flight, passenger, ticket and weather each contain four synthetic rows. A separate booking reference contains four bookings linked to passenger, flight, ticket and payment. Those four bookings reconcile to 7,600 EGP in fares, one cancellation and 4,700 EGP in simulated collected fares.

The Kafka producer continuously creates synthetic events. Portal bookings enter the same event path with complete reference details. Counts depend on the snapshot time; the original v0.1 claims of 6M+ flights and 500K+ bookings are not verified delivery results. No Kaggle ingestion or SQL stored-procedure stage is claimed in the current runtime.

The weather client retains raw responses, request URLs, units and acquisition time. It requests 16 airport/date combinations for the reference grid. It can explicitly replay previously acquired real responses while retaining the original acquisition time; replay is not a new successful network request.

### Analytical grain and dimensions

The grain is one latest row per source_system and booking_id. Batch and Kafka IDs occupy separate source namespaces. Kafka updates are ordered by timestamp, partition, offset and event ID. The configured topic has one partition.

| Table | Purpose and key |
|---|---|
| fact_booking | Latest booking; booking_key |
| dim_passenger | Passenger identity; passenger_key |
| dim_flight | Flight reference; flight_key |
| dim_ticket | Ticket class/reference; ticket_key |
| dim_payment | Simulated payment reference; payment_key |
| dim_airport | Airport reference; airport_key |
| dim_date | Travel calendar; date_key |
| dim_weather | Airport/date daily weather; weather_key |

The fact references passenger, flight, ticket, payment, origin airport, destination airport, travel date and weather. The destination-airport relationship is inactive in the saved Power BI model. Legacy events with missing ticket/payment/weather use explicit Unknown members; missing fares remain null rather than invented revenue.

### Quality contracts

Talend validates unique booking IDs, foreign keys, allowed statuses, ISO timestamps, nonnegative fares and EGP currency. The reference CSV intentionally rejects quoted fields. Spark validates the mart; the PostgreSQL publisher checks file hashes/counts and applies primary/foreign keys within a transaction. Missing or invalid weather fails publication rather than fabricating a successful enrichment.

---

## Booking interface and event delivery

The Rahhal portal runs at localhost:8090. HTML, CSS and JavaScript are served by a Python standard-library HTTP server. PostgreSQL and Kafka clients are installed in the runtime image. No Node build step, external font or CDN is needed.

Arabic uses RTL and English uses LTR. The browser remembers the selection in localStorage while preserving filters and booking-dialog selections. Reference names/identifiers retain their source values. The UI supports flight selection, synthetic passenger and fare selection, simulated payment, creation, booking search/status filters and cancellation.

### Backend integrity

The server chooses the authoritative fare and status; client-supplied prices are not trusted. A UUID Idempotency-Key and request fingerprint prevent duplicate bookings on retries and reject the same key with different selections. A locked inventory row enforces a simulated limit of 100 active portal bookings per reference flight.

A booking and its outbox event commit atomically. Failed delivery remains queued for retry. An advisory transaction lock serializes dispatchers so cancellation cannot overtake creation. SQL is parameterized; local Host, same-origin mutations, allowlisted static files and CSP guards constrain the local demo surface.

| API route | Contract |
|---|---|
| GET /api/catalog | Reference selections |
| GET /api/bookings | At most the latest 200 matching portal bookings |
| GET /api/summary | All portal booking counters and queue/publication state |
| GET /api/health | Database and delivery readiness |
| POST /api/bookings | Create or idempotently retry a booking |
| POST /api/bookings/{id}/cancel | Cancel with idempotent delivery behavior |

Mutations require JSON, X-Portal-Request: 1 and an Idempotency-Key UUID. IDs are JSON strings to preserve large integers in JavaScript. New creation returns 201; an identical retry returns 200. Cancellation uses an empty JSON object.

### Files to inspect during the defense

```text
booking_portal/server.py
booking_portal/static/index.html
booking_portal/static/app.js
booking_portal/static/i18n.js
booking_portal/static/style.css
booking_portal/test_portal.py
```

Portal totals and report totals have different populations: the report also includes reference and continuously generated Kafka bookings. No user authentication, real checkout, refunds, email or ticket issuance is implemented.

---

## Workflow and Talend integration

Airflow DAG hdfs_to_hive_batch_pipeline is scheduled daily, with catchup=False and max_active_runs=1. It has one retry after two minutes. The deployment uses LocalExecutor; Redis is not a prerequisite. A queued task should be investigated using scheduler, database, executor/resource and Spark evidence.

| Ordered task | Actual behavior |
|---|---|
| load_flight_tables | Load six reference Hive tables from HDFS CSV |
| register_streamed_bookings | Register committed Parquet landing as booking_events |
| fetch_airport_weather | Fetch or explicitly replay validated daily weather |
| prepare_booking_reference | Execute the Studio-exported standalone Talend job |
| build_booking_mart | Combine latest events, references and weather in Spark |
| publish_analytics | Verify/publish CSV snapshot to PostgreSQL |

Initial CSV upload is handled by the startup helper, not a separate DAG ingestion task. Kafka and the streaming consumer are continuous Compose services, not repeatedly spawned DAG tasks. The Spark driver runs from the scheduler in client mode and must be reachable by workers.

### Talend source and runtime

The native tJava job is supplied as .item/.properties with a project-aware import ZIP. Studio 8.0.1 imported and ran it on Windows using JDK 11; the standalone export and independent readback passed in the recorded 25 November validation. Airflow runs that exported job with the container Java 17 runtime and container-specific context overrides.

```text
talend/FlightReferenceETL.java
talend/process/flight_reference_etl_0.1.item
outputs/talend_build/flight_reference_etl/flight_reference_etl_0_1.jar
outputs/talend_build/lib/
scripts/run_talend_reference.sh
```

The handwritten small reference jar remains for independent tests; it is not a fallback when the Studio export is missing. A fresh source clone must obtain/build the standalone export before full startup. Rebuilding the Studio job requires replacing the extracted export intentionally; an existing extracted job is not automatically overwritten by the startup helper.

### Practical optimization scope

Pinned dependencies, local Hive client jars, persisted checkpoints, limited Spark cores and precompiled Airflow provider bytecode in the portable image improve repeatability/startup behavior. This delivery does not demonstrate multithreaded high-volume ingestion, Talend pagination or measured million-row throughput. Performance claims require a separate load test.

---

## Power BI and metric interpretation

The editable FlightAnalytics.pbip contains a Desktop-saved TMDL semantic model and PBIR report. It imports eight core CSV tables from outputs/analytics. Power Query parameter AnalyticsFolder selects the local directory. Auto-date definitions can create additional model files; they are not extra business fact tables.

### Report pages

Flight Booking Overview presents booking volume, cancellations, simulated collection and booking-related flight analysis. Weather and Data Quality presents external weather, detail/coverage rates and a booking trace. Use the saved report rather than the illustrative v0.1 screenshot and its unrelated numbers.

| Measure | Definition and interpretation |
|---|---|
| Bookings | Latest bookings in the selected source/filter context |
| Cancellation rate | Cancelled bookings divided by selected bookings |
| Collected EGP | Confirmed bookings linked to simulated Card/Paid reference |
| Weather coverage | Bookings with airport/date weather matches divided by selected bookings |
| Complete detail rate | Bookings with complete reference details divided by selected bookings |
| On time booking rate | Eligible bookings on completed flights departing within 15 minutes |
| Mean departure delay | Signed departure delay of eligible completed-flight bookings |

On-time rate and mean delay are booking weighted, not a distinct-flight performance measure. Unknown legacy fares are not revenue. Daily ERA5 reanalysis does not describe weather at the exact departure minute or establish causation for delay.

### Refresh boundary

Run the six-task analytics workflow and wait for success before Desktop Refresh. Import is not DirectQuery or a live dashboard. Do not read the CSV snapshot while another mart build replaces files. On a source clone, change AnalyticsFolder to the local outputs/analytics directory; the portable launcher rebases it automatically.

Open both pages, use the source_system=batch filter and reconcile the four reference bookings: 25% cancellation and 4,700 EGP collected. Clear filters for the full snapshot. Save with Ctrl+S. Do not regenerate the saved TMDL model with the initial-project generator.

The recorded 23 November Desktop review verified both pages and refresh for that older snapshot. A later saved project was confirmed by the user. The current review verifies generated data and saved definitions; it does not claim a newly observed Desktop rendering unless separately recorded. Existing polish limits include a long card label and scientific notation for some large trace IDs.

---

## Installation and repository structure

Use supported Windows x64 with Intel/AMD virtualization, WSL 2 and Docker Desktop Linux containers. The project recommends 16GB host RAM, at least 8GB for Docker/WSL and 30GB additional Docker disk plus extraction space. Consult current official platform requirements before installing.

| Component | Recorded version |
|---|---|
| Airflow and container Python | 2.9.1 and 3.12 |
| Spark and PySpark | 3.5.1 |
| Spark Airflow provider | 5.0.0 |
| Kafka | 3.9.1 |
| Hive and Hadoop | 3.1.3 and 3.2.1 |
| PostgreSQL | 14 |
| Studio desktop environment tested | Big Data 8.0.1 with Temurin JDK 11 |

### Two setup paths

The separate portable ZIP contains runtime images, six stopped-volume snapshots, exports and source. Extract it fully, initialize Docker, run START_PROJECT.cmd, then REFRESH_ANALYTICS.cmd as needed. Power BI Desktop is optional for report viewing. Runtime execution needs no host Python, Node, Java or Studio.

A Git clone contains source and synthetic samples, not Docker images/volumes or generated Studio exports. Use the agreed integration branch, prepare Python 3.12 in .venv for development tools, supply the Studio export, then run the source startup helper from depi_flight_pipeline. Detailed steps are in the Arabic team handbook.

```powershell
# From depi_flight_pipeline with Docker and Studio export ready
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_flight_pipeline.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\refresh_flight_analytics.ps1 -TimeoutSeconds 3600
```

### Local interfaces and source locations

Booking UI: localhost:8090. Airflow: localhost:8080 using demo airflow/airflow. Spark Master/Worker: localhost:8081 and localhost:8082. HDFS NameNode: localhost:9870. Kafka host endpoint: localhost:19092; inside Docker: kafka:9092. Thrift 9083 and Spark 7077 are protocol endpoints, not web pages. There is no bundled Jupyter service on 8888.

Compose is in airflow/docker-compose.yml and DAGs in airflow/dags. Other folders are booking_portal, config, data, producers, spark_apps, streaming, scripts, talend, powerbi, tests, docs and presentations. Saved generated exports live under ignored outputs. Stop retains data; down -v deletes project volume data and is not the shutdown procedure.

---

## Verification and reproducibility

### Evidence levels

Service health establishes readiness only. Unit/integration checks establish their specific contracts. A successful workflow plus independent stored-data reconciliation establishes the tested pipeline path. Desktop/Studio UI checks have separate recorded dates. A source review alone does not establish performance or execution.

The 26 November defense review reran nine reference/weather tests and seven isolated PostgreSQL/HTTP portal integration tests successfully, and found no Airflow import errors. The current six-task run and independent publication checks are recorded in defense_readiness_20261126.md. That report is the source for current run_id/snapshot_id and totals; do not substitute continuous-stream counts as permanent expected values.

```powershell
# Repository root, Python 3.12 and Java 11+ available
.\.venv\Scripts\python.exe -m unittest discover -s depi_flight_pipeline/tests -v
# From depi_flight_pipeline/airflow
docker compose exec -T booking-portal python /opt/portal/test_portal.py
docker compose exec -T airflow-scheduler airflow dags list-import-errors
docker compose exec -T namenode hdfs dfsadmin -report
```

### Known saved evidence

The original source portable snapshot retained three portal bookings and analytical snapshot 20261125T112842700969Z. Separate-volume restoration retained the original records, then created two isolated test bookings. All six tasks succeeded for portable_e1421df614f34cff8006f6a8a6bc6e24, producing isolated snapshot 20261126T104006082846Z. HDFS reported no missing/corrupt blocks; repeat startup retained data. All 265 ZIP entries were hash-verified. No physical second computer has been tested.

Portable ZIP SHA256:

```text
d480fa81406e4aeed0b8829be06596c4495e45ee59a98116ddbe73f91f02819a
```

The ZIP is a point-in-time runtime release, not a synchronized copy of later bookings or this documentation update. Keep the current defense documents beside it. A complete later-state transfer requires a new consistent export, including volumes.

### Review boundaries

The reference/weather suite uses controlled inputs; its printed weather messages are not proof of new live API acquisition. Some delivery-failure checks mock Kafka; previously recorded live ACK and end-to-end readbacks provide the separate real-broker evidence. This review does not claim load testing, production security, a new Studio build or a new Power BI UI session.

---

## Team coverage and reasons for tool selection

These technical rationales support the declared roles. Individual briefs use proposed rehearsal wording and ask members to confirm personal motivation and actual contributions before presenting them as biography.

### Ahmed Mosaad

Lead the project introduction, the booking-to-event story, Kafka and the final handoff sequence. Kafka separates delivery from consumption and retains events across consumer downtime. Python supports the synthetic producer and portal integration. Docker supplies a shared local service environment. Show source/operational evidence rather than claiming sole authorship of integration work.

### Rawan Wahby

Explain synthetic references, relational keys, the booking grain, Unknown members and data quality. SQL expresses joins and reconciliation clearly; Python supports repeatable data tools; Talend exposes the reference validation as a Studio job. The v0.1 role mentioned Kaggle/stored procedures, but the current report limits demonstration to the implemented local references, Spark SQL and publication.

### Ahmed Sayed

Explain batch versus Structured Streaming, checkpoint recovery, parsing/raw_payload and latest-status mart selection. Spark offers a common distributed processing/SQL model for both finite and continuous input. HDFS retains the landing and Hive catalogs it. This local deployment does not demonstrate cluster-scale benchmark results or end-to-end exactly-once payments.

### Engy Abdelwahab

Explain six dependent DAG tasks, retries, the client-mode driver and the Studio-exported Talend invocation. Airflow tracks finite work and failures; Talend handles explicit reference validation with an inspectable native tJava job. Continuous Kafka services remain under Compose. LocalExecutor does not require adding Redis to solve every queued task.

### Fathy Ebrahim

Explain the two report pages, relationships, DAX and metric boundaries. Power BI links the star to interactive filters and readable measures. PBIP/TMDL/PBIR retain editable definitions for review. CSV import makes the validated local snapshot easy to consume, while requiring explicit refresh and path configuration.

### Ebrahim Nawara

Explain reproducible setup, evidence and limitations, member handoffs and backup. Markdown keeps source documentation reviewable in Git; Word supports editing and PDF supports distribution. GitHub preserves source history, while Docker volume backups preserve operational state. The defense should close with a result trace and known limitations rather than unverified scale claims.

---

## Defense runbook and changes from v0.1

### Suggested demonstration sequence

Allow approximately 15–18 minutes for six presenters plus questions, adapting after rehearsal. Ahmed Mosaad introduces the problem and shows the bilingual UI. Rawan shows reference keys and quality rules. Ahmed Sayed follows an event through Kafka/HDFS to the latest-row mart. Engy shows the six-task Airflow run and Talend execution log. Fathy shows the saved Power BI pages and explains batch-filter reconciliation. Ebrahim closes with setup, evidence, backup and scope.

Prepare one confirmed and one cancelled synthetic booking and record their IDs. Refresh analytics before the presentation and retain a completed run in case internet or a live refresh is slow. An archived run is explicitly labelled as recorded evidence. A live booking appears in the report only after stream processing, workflow completion and Desktop Refresh.

### Material corrections to the attached original

| v0.1 statement | Updated delivery |
|---|---|
| Streaming and batch without operational UI | Added bilingual portal, durable outbox and cancellation |
| 6M+ flight / 500K+ booking figures | Replaced with synthetic reference scope and dated snapshot evidence |
| Real-time weather | Daily ERA5 reanalysis with acquisition provenance and explicit replay |
| Airflow/Python versions and reversed ports | Actual pinned versions and localhost endpoints |
| Jupyter 8888 | Removed; not a deployed service |
| Redis solves queued tasks | LocalExecutor-specific diagnosis |
| Illustrative dashboard screenshot | Saved PBIP report and precise metric definitions |
| Large-scale Talend/pagination and multithreading | Actual reference ETL and measured validation scope |
| Claimed repository tree | Actual paths and missing fresh-clone runtime assets |

### Limitations and next work

Future production work includes identity/access control, real airline/payment APIs, migrations, TLS/managed secrets, operational monitoring, scalable storage and load tests. A multi-tenant public deployment, real refunds and cloud BI refresh are separate projects. The current single-node local app is a demonstrable educational integration.

References: the component README, Arabic team handbook, analytics integration and component READMEs, and the dated defense readiness report. Official installation/format links are collected in the handbook. This v0.2 supersedes the supplied v0.1 explanation; the original PDF remains unchanged for provenance.
