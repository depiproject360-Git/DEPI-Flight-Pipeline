# Purpose

Rahhal is a flight-booking and analytics demonstration developed for the Digital Egypt Pioneers Initiative (DEPI). This architecture baseline records the implemented system, its data contracts, delivery responsibilities, Azure deployment and operating procedures as of 8 December 2026. It is the technical handover reference for reviewers and the project team.

## Introduction/Executive Summary

The platform connects an Arabic/English booking interface to PostgreSQL transactions, a durable event outbox, Kafka, Spark Structured Streaming, HDFS, Hive, Airflow and Talend. A validated booking star is published transactionally to PostgreSQL and exported for Power BI. Booking, cancellation, cash collection and refund examples use synthetic data and sandbox payments.

The existing Docker runtime is deployed on an Ubuntu Azure VM under student credit. Caddy supplies public HTTPS and authentication. Windows retains Power BI Desktop and Talend Studio for authoring. The four-page FlightAnalytics report is published in Power BI Service and imports protected HTTPS CSV snapshots.

| Delivery area | Established result |
| --- | --- |
| Cloud execution | Seven-task Airflow run completed on 7 December; committed operational snapshot contains 1,075 bookings. |
| Reporting | Power BI Service on-demand refresh completed on 8 December, 11:53:44–11:53:50 Cairo time. |
| Engineering access | VS Code Remote SSH connects to the VM project; local files remain independent. |
| Cost control | Explicit start/deallocate controls and an automatic VM stop guard support on-demand operation. |
| Handover action | Portal, Airflow and cashier credentials were subsequently rotated. Update saved Power BI source credentials before its next refresh. |

Acceptance is based on completed workflows and saved-data reconciliation. A healthy container, successful login or visible dashboard alone does not establish successful end-to-end processing. This release is an operated demonstration, with the production limitations stated later in this document.

# Solution Architecture Stakeholders

The following allocation defines workstream responsibility for delivery and handover. Ahmed Mosaad coordinates architecture, integration and release acceptance. Each owner maintains its component's code, instructions and verification evidence. The allocation is not a claim of individual historical commit authorship or a signed approval record.

| Team member | Role | Workstream responsibility |
| --- | --- | --- |
| Ahmed Mosaad | Team Leader | Architecture, Azure deployment, integration, operational access and final delivery coordination. |
| Rawan Wahby | Power BI Developer | Semantic model, DAX measures, report pages, publication and refresh verification. |
| Ahmed Sayed | Ingestion Engineer | Booking API/event contracts, PostgreSQL outbox, Kafka publication and source ingestion. |
| Fathy Ebrahim | Data Processing Engineer | Spark transformations, HDFS/Hive storage, booking mart and distributed scale workloads. |
| Ebrahim Nawara | Workflow and ETL Engineer | Airflow dependencies, Talend reference ETL, full/incremental load operation and recovery. |
| Engy Abdelwahab | Quality and Documentation Engineer | Data quality, reconciliation, integration evidence, documentation and handover checks. |

## Definitions, Acronyms and Abbreviations

| Term | Definition |
| --- | --- |
| DAG | Directed acyclic graph: the dependency-ordered Airflow workflow. |
| ETL | Extract, transform and load: reference preparation and analytical transformations. |
| HDFS / Hive | Distributed file storage and SQL table/metadata layer. |
| Outbox | Event saved with a business change in one PostgreSQL transaction, then sent to Kafka. |
| Checkpoint | Persisted progress for recovery; streaming and analytics use separate checkpoints. |
| PBIP / TMDL | Editable Power BI project and tabular model definitions. |
| NSG / RBAC | Azure network security group and role-based access control. |
| ASR | Architecturally significant requirement affecting the system design. |

# Scope

The baseline covers the flight project from booking and reference ingestion through analytical publication and report consumption. It includes source, synthetic samples, Docker configuration, job definitions, deployment tooling, tests, operating controls and technical documentation.

| Workstream | Included capability |
| --- | --- |
| Booking experience | Synthetic catalog, booking, status/search, cancellation and Arabic/English interface. |
| Cashier experience | Restricted sandbox cash collection and refund processing with audit state. |
| Data ingestion | Seed and international CSVs, attributed weather, transactional outbox, Kafka and streaming landing. |
| Analytics | Talend preparation, Spark enrichment/validation, Hive star, PostgreSQL publication and exports. |
| Reporting | Four Power BI pages, separate benchmark metrics and protected cloud imports. |
| Platform | Local Docker, Azure VM, Caddy HTTPS, VS Code Remote SSH and start/deallocate controls. |
| Delivery | Source synchronization, validation evidence, backup utilities and team handover. |

## Out of Scope

Real bank settlement, ticket issuance, genuine passenger records, production high availability, contractual uptime/latency targets and a general administrator portal are outside this release. The cashier workspace manages collections and refunds; it is not an airline back-office application.

Azure Data Factory, Databricks, ADLS Gen2, Synapse, Purview, Key Vault, Azure Machine Learning and centralized Log Analytics are not implemented runtime services. Product examples in the supplied template have been replaced with the actual VM-hosted architecture.

The one-million and five-million booking workloads are separate synthetic benchmarks. Their compact Gold aggregates appear on dedicated report pages. They are not the 1,075-row operational dataset, and their detailed processing was not rerun as an Azure scale benchmark.

# Context

## Business Analysis

Rahhal demonstrates how operational transactions can be connected to traceable analytical reporting. Customers need reliable booking responses; cashiers need controlled payment actions; analysts need reconciled measures and explicit data freshness. Engineers need a repeatable workflow and a recoverable publication boundary.

| Use case | Expected result | Owner |
| --- | --- | --- |
| UC1: book and cancel | Save valid synthetic reservations and lifecycle changes without duplicate effects on retry. | Ahmed Sayed |
| UC2: collect and refund | Apply authorized sandbox cashier actions and retain payment state. | Ahmed Mosaad |
| UC3: build analytics | Reconcile current booking state, fares, payments and weather. | Fathy Ebrahim |
| UC4: operate workflows | Execute the DAG and resume from a committed load checkpoint. | Ebrahim Nawara |
| UC5: explain performance | Present operational and separately labelled benchmark measures. | Rawan Wahby |
| UC6: accept delivery | Review contracts, test results, readback evidence and handover documentation. | Engy Abdelwahab |

## Data Architecture

Three boundaries serve different needs: PostgreSQL operational transactions; HDFS/Hive processing and history; PostgreSQL/CSV analytical serving. Source-key namespaces distinguish batch, international reference and Kafka bookings. One latest-state fact record represents each analytical booking key; a cancellation changes that record rather than adding a second booking.

## Infrastructure Architecture

Windows hosts authoring and operator tools. Docker Compose supplies the local runtime. Azure hosts the same core containers on a single Linux VM with independent credentials and persistent named volumes. This reuses the working implementation within student-credit and demonstration constraints, while accepting a single-host failure domain.

# Requirements

## Business Drivers and Goals

| Goal | Acceptance measure |
| --- | --- |
| BG1: traceable integration | Follow a booking through HTTP, outbox, Kafka, HDFS/Hive, Spark and PostgreSQL analytics. |
| BG2: trustworthy measures | Reconcile counts, status, fare and collected payment totals before publication. |
| BG3: reviewable delivery | Provide readable source, a protected HTTPS demonstration and a published report. |
| BG4: controlled operating cost | Start only when needed, explicitly deallocate and retain the automatic stop guard. |

## Functional Requirements

| ID | Requirement | Verification |
| --- | --- | --- |
| FR1 | Validate booking input, catalog choices and prices server-side. | Portal contract and integration checks. |
| FR2 | Commit a business change and its outbox event together; protect retries. | Transaction, idempotency and concurrency checks. |
| FR3 | Land Kafka events continuously with a recovery checkpoint. | Acknowledgements and stored event readback. |
| FR4 | Execute references, weather and analytical stages in dependency order. | Completed seven-task Airflow run. |
| FR5 | Publish a validated eight-table analytical star. | Manifest, checksum, relationship and totals gates. |
| FR6 | Serve operational and independent benchmark report tables. | Ten protected CSV exports and Service refresh history. |

## Non-functional Requirements

Recoverability, integrity, maintainability and bounded resource use take priority over production throughput. Persistent volumes, checked manifests, publication rollback, one active DAG run and documented operator commands implement these requirements. No unmeasured latency, throughput or uptime commitment is made.

## Architecturally Significant Requirements

ASR1 preserves booking/outbox transaction integrity. ASR2 commits PostgreSQL data and analytical progress together. ASR3 separates operational measures from benchmark scenarios. ASR4 retains state through VM deallocation. ASR5 excludes cloud secrets from published source and report models.

# Constraints, Assumptions and Risks

## Constraints

Student credit is the sole cloud budget. Runtime is on demand, not a continuously available service. A fresh complete setup requires the documented Docker images, Windows authoring tools and an actual Talend Studio standalone export. Operational CSV exports are bounded to 100,000 rows per table; benchmark reporting collects at most 10,000 aggregate groups.

## Assumptions

Bookings, passenger profiles and payments are synthetic. Airport geography and acquired weather have provenance. International weather remains Unknown when not acquired. The operator retains its Azure authentication, SSH key and ignored connection file. Power BI readers retain the account/workspace access appropriate to their deployment. No paid license or trial was provisioned.

## Risks

| Risk | Effect | Control and owner |
| --- | --- | --- |
| VM failure or exhausted credit | Hosted runtime is unavailable. | Pre-demo checks and on-demand deallocation; Ahmed Mosaad. |
| Internet-wide SSH | Port 22 receives connection attempts from any address. | Key authentication and pinned host identity; explicit operator exception; Ahmed Mosaad. |
| Interrupted publication | Hive/CSV can differ from the last PostgreSQL commit. | Refresh only after completed DAG/staging; Ebrahim Nawara. |
| Credential rotation | Saved Power BI source sign-in no longer works. | Update credentials and verify another Service refresh; Rawan Wahby. |
| Disk loss | Local named volumes are not a separate-site backup. | Backup/restore procedures and evidence review; Engy Abdelwahab. |

## Users and Personas

Customers book and cancel their own synthetic reservations. Cashiers review pending collections and refunds. Analysts consume report measures and freshness. Engineers edit/test components and inspect logs. The team leader controls Azure operation, integration and release handover.

# Baseline Architecture

The baseline is the implemented Windows/Docker environment preceding cloud deployment. It remains the authoring and development platform. Azure reuses it rather than replacing processing with managed analytics products.

## Conceptual View

| Stage | Local implementation | Result |
| --- | --- | --- |
| Sources | Seed CSV, international references, weather and booking API. | Synthetic and attributed input contracts. |
| Ingestion | API/outbox, Kafka and Spark Structured Streaming. | Durable business changes and HDFS landing. |
| Processing | Airflow, exported Talend Java job and Spark SQL. | Validated and enriched latest booking state. |
| Serving | Hive star, PostgreSQL star and CSV manifests. | Reconciled analytical snapshots. |
| Consumption | Power BI Desktop and SQLTools. | Four report pages and SQL inspection. |

## Logical View

The portal writes into flight_portal in PostgreSQL. Its outbox publisher sends lifecycle events to Kafka. Spark persists events as HDFS Parquet using an independent streaming checkpoint. Airflow registers source tables, acquires weather, prepares references, reads committed analytical state, builds the mart and publishes the result.

## Data View

### Data Ingestion

Seed files are uploaded to HDFS; synthetic/live demonstration events enter through Kafka. Weather acquisition preserves request/source metadata.

### Data Storage

Persistent Docker volumes retain database files, Kafka state, HDFS blocks/namespace and Hive metadata. Analytical snapshots and checkpoints are separate from the source repository.

### Data Processing

Talend validates reference contracts; Spark performs joins, latest-state selection, enrichment and analytical validation. PostgreSQL applies transactional publication checks.

### Data Sharing

Power BI imports bounded CSV exports. SQL inspection uses localhost connections. No public database endpoint is needed.

## Deployment View

Local mapped ports bind to 127.0.0.1. Services communicate over the Compose network. Talend Studio and Power BI Desktop are Windows authoring applications, not Linux web services.

# Target Solution Architecture

## Conceptual View

The implemented cloud release places the runtime on an Azure Ubuntu VM. Caddy authenticates browser traffic and terminates HTTPS. It forwards application requests to the booking portal and serves staged CSV files through protected /analytics/ paths. Power BI Service imports that source independently of the customer interface.

| Boundary | Connection | Responsibility |
| --- | --- | --- |
| Browser to Azure | HTTPS 443; HTTP 80 certificate/redirect handling. | Gateway TLS, authentication and routing. |
| Operator to VM | SSH 22 using a private key and pinned host key. | VS Code editing, tunnels and operating commands. |
| Container network | Kafka, HDFS, Hive, Spark and PostgreSQL endpoints. | Internal runtime communication. |
| Power BI Service to Azure | Protected HTTPS CSV requests. | Snapshot refresh and report import. |

## Logical View

Customer → HTTPS gateway → booking API → PostgreSQL transaction/outbox → Kafka → Spark streaming → HDFS Parquet. The analytical workflow consumes references, weather and landed events, builds Hive/CSV outputs, commits PostgreSQL analytics and stages the reporting snapshot. Power BI imports the ten completed exports.

Persistent state is retained on VM-backed named volumes. Deallocation releases compute while preserving disks and files. Imported report data remains viewable when the VM is stopped; a new source refresh requires the gateway and prepared snapshot to be available.

## Architecture Decisions

| Decision | Rationale and tradeoff |
| --- | --- |
| Docker on one VM | Reuse the tested runtime within student-credit constraints; accept one-host failure risk. |
| Transactional outbox | Avoid the gap between a business commit and event publication; consumers still handle retries. |
| Protected CSV imports | Avoid exposing database ports; freshness remains explicitly snapshot-based. |
| Independent cloud PBIP | Preserve the original local model while changing cloud source imports. |

# Technology View

| Layer / tool | Implemented role | Integration |
| --- | --- | --- |
| Python | API, event producer/outbox, weather acquisition and utilities. | PostgreSQL, JSON contracts and manifests. |
| Kafka 3.9.1 | Booking lifecycle event transport. | Spark Kafka connector and persisted offsets. |
| Spark 3.5.1 | Structured Streaming, joins, latest state, mart and scale workloads. | HDFS Parquet and Hive Metastore. |
| Airflow 2.9.1 | Seven-task DAG, retries, dependency control and execution logs. | SparkSubmitOperator and BashOperator. |
| Talend Studio 8.0.1 / Java | Reference ETL authoring and exported validation job. | Java runtime under Airflow; prepared CSV read by Spark. |
| Hadoop 3.2.1 / HDFS | Event landing, warehouse data and recovery state. | Persistent NameNode/DataNode volumes. |
| Hive 3.1.3 | SQL table definitions and analytical metadata. | Spark SQL and Hive Metastore. |
| PostgreSQL 14 | Portal transactions, Airflow metadata and analytical serving. | Separate databases, constraints, locks and transactions. |
| Power BI Desktop / Service | Editable PBIP/TMDL, measures, four pages and cloud report. | Local CSV or authenticated Web.Contents import. |
| Docker Compose / Ubuntu | Local and cloud runtime lifecycle. | Service health checks and named volumes. |
| Caddy 2.10.2 | HTTPS, Basic authentication and reverse proxy/static source. | Azure DNS and internal portal endpoint. |
| VS Code / Remote SSH / SQLTools | Source editing, VM access and SQL inspection. | SSH keys, tunnels and localhost database profiles. |
| Git / GitHub / PowerShell | Versioning, source publication and operator launchers. | Isolated publication checkout and private local settings. |

Tool availability is distinct from execution evidence. The validation appendix identifies the completed workflows, stored outputs and known limits behind this release.

# Platform Support Services

### Network Services

One Azure VNet/subnet, network interface, public IP/DNS and NSG support the demonstration. The host is rahhal-depi-616e6bab.belgiumcentral.cloudapp.azure.com. Ports 80/443 serve Caddy. At the operator's explicit request, SSH port 22 accepts any source IP; key authentication remains required. Other service mappings stay localhost/internal.

### Security

Caddy protects portal and analytical source with Basic authentication. Application sessions, CSRF checks, ownership enforcement and cashier-role validation protect business actions. The gateway stores a bcrypt password hash. Cloud environment files, keys and private access records remain outside Git.

### Monitoring, Logging and Alerting

Operators inspect Compose health/status, gateway/application logs, Kafka publication state, Airflow task history, export manifests, PostgreSQL audit/checkpoint records and Power BI Refresh history. Azure power-state/activity checks support infrastructure operation. Managed Log Analytics, automated paging and a SIEM are not deployed.

### DevOps

The public source publisher reads saved nonignored flight files, scans recognized credential patterns including nested archives, and uses an isolated checkout. It fetches remote changes, requires fast-forward integration and performs a nonforced push. It does not change the source checkout's index/history or copy runtime databases and secrets. Feature branches and review remain the development workflow.

## Integration View

| Handoff | Contract | Recovery behavior |
| --- | --- | --- |
| Portal to Kafka | Transactional outbox and versioned JSON event. | Retain pending outbox rows and retry delivery. |
| Kafka to HDFS | Spark checkpoint and Parquet landing. | Resume committed streaming offsets. |
| Talend/weather to Spark | Prepared references, metadata and audits. | Reject invalid references; disclose missing weather. |
| Spark to PostgreSQL | Eight CSVs, schema/count/checksum manifest, parent snapshot. | Roll back stale or inconsistent publication. |
| Staging to Power BI | Ten protected HTTPS CSVs. | Refresh after completed staging; check Service result. |

# Data View

### Data Sources

Four Egyptian reference flights and 104 fictional international route patterns form a 108-flight catalog. International references add 1,000 synthetic passenger profiles. Airport geography is attributed to OurAirports; schedules and fares are scenario inputs. Weather is acquired with source metadata. International weather stays Unknown when not covered.

### Data Ingestion

Batch upload seeds HDFS. Talend validates booking references and foreign-key/value rules. The API commits a business action with its outbox event; the publisher sends it to Kafka. A separate producer supplies synthetic demonstration events. Spark lands these records before analytical registration.

### Data Storage

| Dataset | Storage and grain | Purpose |
| --- | --- | --- |
| Portal transactions | PostgreSQL flight_portal; booking/payment/outbox/session records. | Operational integrity and retries. |
| Raw booking events | HDFS Parquet; landed events with Kafka coordinates. | Replayable input and lineage. |
| Reference/weather | CSVs, Hive tables and provenance/audit files. | Validated enrichment. |
| Latest analytical state | Immutable HDFS snapshot referenced by committed progress. | Full/incremental recovery boundary. |
| Booking star | Hive/CSV and PostgreSQL analytics schema; one latest booking record. | Curated operational reporting. |
| Benchmark layers | Separate HDFS run directories and Hive databases. | Persisted scale tests and bounded Gold reports. |

Bronze stores benchmark lifecycle events. Silver retains the latest benchmark event per booking with reference attributes. Gold aggregates booking counts and exact scenario amounts. This naming applies to the benchmark paths; the operational path is not a deployed Delta Lake or managed lakehouse.

Raw data, checkpoints and candidate states are retained; no automatic pruning policy is implemented. Never delete the HDFS state referenced by PostgreSQL's committed checkpoint. Promote reporting exports only after successful processing and publication.

# Data Processing

| Order | Airflow task | Output / gate |
| --- | --- | --- |
| 1 | load_flight_tables | Loads six seed references and international extensions into Hive. |
| 2 | register_streamed_bookings | Registers and validates landed booking events for the selected mode. |
| 3 | fetch_airport_weather | Acquires/replays weather with explicit provenance. |
| 4 | prepare_booking_reference | Runs the actual Talend-exported Java validation job. |
| 5 | read_committed_checkpoint | Reads authoritative PostgreSQL snapshot/progress. |
| 6 | build_booking_mart | Merges state, validates the star and exports CSV/state manifests. |
| 7 | publish_analytics | Checks checksums, integrity and totals; commits data and progress together. |

Full mode rebuilds from all valid landed events and replaces the PostgreSQL star. Incremental mode reads committed topic/partition offsets, merges new latest events and inserts/updates changed PostgreSQL rows. References are reread; Hive and CSV outputs remain full snapshots. A first incremental run requires a full baseline.

The DAG serializes analytical runs. A PostgreSQL advisory lock, parent check and transaction protect publication. Retrying the same committed snapshot is a no-op. Corrupted files, stale parent state, orphan keys or mismatched totals cause rollback. Physical deletes, source resets and changed transformation contracts require a controlled full refresh.

### Data Consumption

Power BI imports bounded exports; SQLTools supports separate analytical inspection. The original model reads local CSVs. Its cloud clone uses a stable HTTPS base and RelativePath for each Web.Contents request. Authentication is saved by Desktop/Service rather than embedded in TMDL.

### Metadata

Hive Metastore defines processing tables; TMDL defines report tables, measures and relationships. Manifests record snapshot, schema, counts, SHA-256, load mode, parent state and Kafka offsets. PostgreSQL refresh audit and pipeline_checkpoint establish committed publication. Hive/CSV are outside that transaction; report refresh must wait for the completed operation.

# Analytical Model and Power BI

| Table | Key / relationship | Verified cloud rows |
| --- | --- | --- |
| fact_booking | booking_key; one latest analytical record. | 1,075 |
| dim_airport | airport_key; origin and destination roles. | 32 |
| dim_date | date_key; fact travel_date_key. | 4 |
| dim_flight | flight_key. | 108 |
| dim_passenger | passenger_key. | 1,004 |
| dim_payment | payment_key. | 4 |
| dim_ticket | ticket_key. | 5 |
| dim_weather | weather_key, including explicit Unknown. | 17 |
| scale_gold | Independent benchmark table. | 56 aggregate groups |
| global_gold | Independent global benchmark table. | 3,120 aggregate groups |

These counts identify a verified snapshot, not fixed production volumes. Booking keys use batch:, international: and kafka: namespaces. Facts reference seven dimensions, with two airport roles. Scenario fares and collected synthetic payments are different measures and must not be presented interchangeably.

| Report page | Reader question |
| --- | --- |
| Flight Booking Overview | Current operational bookings by carrier, status and date. |
| Weather and Data Quality | Weather enrichment and known reference coverage. |
| Big Data - Synthetic Scale | Reconciliation of the one-million-booking scenario. |
| Global Bookings - Synthetic | Separate five-million-booking scenario by route, country, date and status. |

The observed operational report showed 1,075 bookings, 8.9% cancellation, 22.34M EGP collected synthetic fares and 0.7% weather match. Missing international weather is disclosed. Benchmark totals must not be added to operational bookings.

The separate million-booking test validated 1,100,000 events and 56 Gold groups. The global test reconciled 5,000,000 bookings and 11,050,000 lifecycle events. Aggregate exports were copied for Azure reporting; this does not establish cloud execution of the detailed workloads.

# Data Quality and Governance

## Data Quality

| Quality gate | Implementation and consequence |
| --- | --- |
| Reference validity | Talend rejects duplicates, orphan references, invalid statuses/timestamps, negative fares and mixed currency. |
| Event validity | Field and Kafka-coordinate validation records valid/invalid landing counts. |
| Latest-state integrity | Source namespaces and deterministic ordering prevent duplicate analytical lifecycle rows. |
| Star integrity | Required columns, supported types, primary/foreign keys and counts are checked. |
| Publication integrity | SHA-256, parent snapshot, lock and business reconciliation gate the commit. |
| Benchmark integrity | Persisted Bronze/Silver/Gold are read back; counts, cancellations and sums reconcile. |
| Reporting integrity | Review import counts, source freshness and Service Refresh history. |

## Data Governance View

Workstream owners review changes and provide component evidence. Ahmed Mosaad accepts integrated delivery. Engy Abdelwahab maintains reconciliation and limitations. Rawan Wahby owns report definitions and freshness. No enterprise data catalog, regulatory certification or automated cross-system lineage deployment is claimed.

### Metadata Management

Technical metadata resides in schemas, Hive Metastore, export manifests, PostgreSQL audit/checkpoint tables and Power BI TMDL. Business definitions distinguish booking, current status, fare, collection, cancellation and weather match. Source-to-report lineage is represented by explicit code and dataset handoffs.

Changes to contracts, schema or transformation semantics require impact review and usually a full analytical baseline. The public source mirror is a distribution channel, not production CI/CD approval. Development remains subject to feature branches, peer review and the repository contribution guide.

# Data Protection and Information Security

## Data Protection View

Published scenarios are synthetic. Genuine PAN/CVV and bank settlement are not processed. Session tokens, password hashes, keys, access records, runtime databases and backup stores remain private. Publication excludes ignored outputs, environments and local credentials.

### Identity and Access Management

Azure uses the authenticated school subscription. SSH uses a dedicated private key and pinned host identity. The VM system identity has scoped read/deallocate permissions for the automatic guard. Caddy protects portal/source access; the application enforces session ownership and a one-hour cashier role. Airflow has its separate demo administrator login.

### Data Classification

Public: reviewed source, synthetic samples, schemas and this document. Internal: operational evidence and configuration without secrets. Restricted: actual credentials, SSH keys, session tokens, detailed backup stores and nonpublic account information. No genuine passenger dataset is approved for this release.

### Data Encryption

Public traffic uses gateway TLS; operator traffic uses SSH. Portal credentials are represented by a bcrypt hash in gateway configuration. Internal single-host Docker traffic is not claimed to use service-to-service TLS. Customer-managed encryption keys and a managed Key Vault lifecycle are not implemented.

### Network Security Policies

Web ports and SSH are public. Database and engineering interfaces remain localhost/internal. Internet-wide SSH was explicitly requested on 8 December and increases exposure to login attempts. It is a recorded demonstration exception; authentication still requires the key.

### Security Monitoring and Logging

Inspect application audits, gateway/container logs, Airflow history and Azure activity. Do not include secrets in logs or review packs. Three demo-facing credentials were rotated on 8 December; portal authentication was verified afterwards. Power BI's saved source credentials require a separate update before the next refresh.

# Deployment View

### Environment Decomposition

| Environment | Purpose | Boundary |
| --- | --- | --- |
| Windows | VS Code, Git, Power BI Desktop and Talend Studio. | Private installed tools/settings are outside Git. |
| Local Docker | Development and integration verification. | Localhost ports and local persistent volumes. |
| Azure demo | VM rahhal-demo, resource group rg-rahhal-demo, Belgium Central. | Standard_B4as_v2: 4 vCPU, 16 GiB; 128 GiB Standard SSD; single-host runtime. |
| Power BI Service | My workspace report and semantic model. | Imported data; refresh requires Azure HTTPS availability. |
| Public GitHub | Flight-only source distribution. | No runtime databases, images, keys or installed applications. |

### Platform Services

The deployment directory contains Bicep, bootstrap, destination credential configuration, Compose overrides, Caddy routing, start/stop, analytics refresh/staging and validation helpers. A private bundle includes the actual Talend standalone export; a fresh installation must export/build its documented dependencies.

### Network View

The VM NIC attaches to the demo subnet/VNet and NSG. Public Azure DNS resolves to its public IP. Caddy handles HTTPS, internally forwards portal requests and serves the prepared read-only analytical directory. SSH forwarding makes engineering pages available on the operator's localhost without opening their service ports to the internet.

### Cross-environment Data Promotion

Deploy reviewed source and approved synthetic references, then configure independent destination secrets. Do not publish private settings or saved databases. After a successful cloud DAG, stage eight operational tables and two approved benchmark aggregates, then refresh the cloud report separately.

VS Code Remote SSH edits /home/rahhaladmin/rahhal. Local source remains independent: changes are not automatically synchronized with the VM or GitHub. Rebuild/restart affected containers when changing runtime code/configuration. Source publication does not redeploy containers or update Power BI.

# Azure Connection and Operation

## Connect and Start

1. On the configured Windows computer, open the repository root. Azure CLI uses the ignored .local-validation/azure_config sign-in. Connection settings are in ignored outputs/azure_demo_connection.json. New operators must authenticate to the intended subscription and configure their own authorized SSH access.

2. Double-click start srvr.cmd. It invokes control_demo.ps1 -Action start, starts the VM, runs start_demo.sh, waits for services and uploads seed references. Wait for success before closing the console. It then opens the protected HTTPS portal.

3. In VS Code select Remote-SSH: Connect to Host, choose rahhal-azure and open /home/rahhaladmin/rahhal. To inspect Airflow, run ssh -L 18080:127.0.0.1:8080 rahhal-azure and open http://localhost:18080 using the private Airflow login.

## Refresh Analytics and Power BI

4. From the VM project root run bash deployment/azure/refresh_analytics.sh full, or incremental after a full baseline. The helper triggers and monitors a scheduler-driven run, stages exports on success and pauses the DAG afterwards. VM start does not refresh analytics.

5. After any portal-password change, update the Web source's Basic credentials in Power BI Desktop and Service. Keep credentials out of the model. Select Refresh now on the FlightAnalytics semantic model and check Refresh history for Completed. Pipeline and report refresh are separate operations.

## Stop and Resume

6. Double-click shutdown srvr.cmd. It attempts graceful container stopping and then deallocates the VM. Confirm PowerState/deallocated. This stops compute allocation; retained disks, public IP and other resources may continue consuming credit.

The automatic guard checks every five minutes and stops after approximately four hours of uptime, with a daily 21:00 UTC fallback window. It remains enabled. Resume with the start launcher, check health and preserve named volumes and existing secrets.

## Troubleshooting

A timeout calls for power-state/DNS checks. A 401 requires gateway credentials. A 502 while /analytics/ works points to the portal/backend. On 8 December, a portal-to-PostgreSQL DNS failure was corrected by recreating the portal container while preserving database volumes; authenticated root and API health then returned HTTP 200.

# Addressing Key Quality Attributes

### Performance

The verified Service refresh took six seconds before credential rotation. It is one observation, not an SLA. Persisted benchmark results establish correctness at documented sizes, not commercial request throughput or multi-node speedup.

### Scalability

Spark partitions and benchmark datasets demonstrate distributed APIs/storage. The deployed VM still has one-host CPU, memory and disk limits. More partitions do not add cores. Production expansion needs sizing, skew tests, retention and independent serving capacity design.

### Reliability

Transactions/outbox, streaming checkpoints, transactional analytical progress and persistent volumes support recovery. VM and disk are a shared failure domain. Backup scripts implement a local cold full/incremental chain; a complete Azure disaster-recovery restore has not been established.

### Security

TLS, CSRF, ownership, cashier roles, scoped identity and SSH keys protect defined boundaries. Shared demonstration identities and internet-wide SSH remain limitations. A production release needs individual identities, managed secret lifecycle and monitored/restricted access.

### Maintainability

Component guides, contracts, tests, editable PBIP/Talend artifacts and independent deployment overrides support change. Windows source, VM source, deployed containers and published reports have separate update steps and must be kept explicit.

### Governance

Owners review workstream changes and evidence; the team leader accepts integration and handover. Public code access does not grant repository write permission, provide portal credentials or share the private report workspace.

### Cost

Explicit deallocation, the automatic guard and on-demand analytics conserve student credit. No paid Power BI upgrade was purchased. Recheck remaining credit and current Azure charges before future demonstrations; this document does not assert a current credit balance or quote.

# Architecture Constraints and Limitations

| Boundary | Current limitation | Release implication |
| --- | --- | --- |
| Availability | Single VM; no failover or full cloud restore validation. | Operated demonstration rather than unattended production. |
| Data currency | Imported reports use completed snapshots. | Show freshness and run the full update sequence when needed. |
| Incremental processing | Events/PostgreSQL are incremental; references/Hive/CSV rebuild. | Do not claim full-stack CDC or Delta Lake. |
| Consistency | Hive/CSV are outside the PostgreSQL transaction. | Wait for completed publication and staging. |
| Serving size | 100,000-row operational export guard. | Use bounded Gold aggregates for benchmark reporting. |
| Access | Shared demo credentials; SSH from any IP. | Document the exception and retain key authentication. |
| Payments/admin | Sandbox cashier, no bank settlement or general admin UI. | Do not represent the portal as an airline back office. |
| Cloud products | VM-based runtime, no managed analytics stack. | Describe Azure integration as actually deployed. |
| Backup | Utility/tests exist; full Azure restore remains unverified. | Off-host restore testing is follow-up work. |
| Credential rotation | Occurred after the verified Service refresh. | Update saved source credentials and recheck refresh before presentation. |

Remaining hardening is follow-up work, not delivered production capability. The initiative handover consists of reviewed source, this architecture, setup instructions and dated evidence. No approval, certification or production-readiness claim is inferred from the presence of a tool or document.

# Appendix

## Validation and Release Evidence

| Evidence | Result and scope |
| --- | --- |
| Azure integration, 7 Dec 2026 | 13 isolated portal integration tests passed; HTTPS, catalog, secure cookie and two synthetic payment/cancellation flows checked. |
| Cloud DAG, 7 Dec 2026 | Seven tasks completed: azure_demo_20261207T161821Z_13990. Snapshot 20261207T161914221409Z contains 1,075 bookings. |
| Independent readback | Confirmed/cancelled payment analytics reconciled in PostgreSQL; eight Hive source tables checked; state persisted through resume. |
| Power BI, 8 Dec 2026 | Four pages published; on-demand Service refresh completed 11:53:44–11:53:50 Cairo time. |
| Operations, 8 Dec 2026 | Start command completed; service readiness and authenticated portal/API health passed. Earlier deallocate/resume was verified. |
| Credentials, 8 Dec 2026 | Portal, Airflow and cashier values rotated; new Portal authentication returned HTTP 200. |
| Publication checks, 8 Dec 2026 | Four isolated publication tests and five Azure packaging/credential/guard tests passed. |

## Acceptance Checklist

Before a demonstration, confirm student-credit availability, start the VM, check HTTPS/API health and use the separate cashier key only for sandbox actions. Run the analytical DAG when freshness is required. Update Power BI credentials after rotation, verify Refresh history and present benchmark metrics separately. Deallocate after the session.

Ahmed Mosaad coordinates acceptance. Rawan Wahby checks report measures/refresh; Ahmed Sayed checks source/events; Fathy Ebrahim checks analytical readback; Ebrahim Nawara checks workflow/recovery; Engy Abdelwahab checks reconciliation, documentation and evidence. Formal signatures are not asserted.

# Appendix – Source and Handover Index

| Reference | Source / deliverable |
| --- | --- |
| REF.1 | https://github.com/depiproject360-Git/DEPI-Flight-Pipeline |
| REF.2 | depi_flight_pipeline/README.md and docs/team_handbook_ar.md |
| REF.3 | deployment/azure/README.md, main.bicep and Compose overrides |
| REF.4 | booking_portal/README.md, server.py, security.py and test_portal.py |
| REF.5 | airflow/dags/batch_hive_pipeline.py |
| REF.6 | docs/analytics_load_modes.md and scripts/load_analytics_postgres.py |
| REF.7 | powerbi/README.md and FlightAnalytics PBIP/TMDL |
| REF.8 | talend/README.md, Java source and Studio import archive |
| REF.9 | docs/big_data_v03.md and docs/global_bookings.md |
| REF.10 | docs/data_backups.md and tests/README.md |
| REF.11 | Repository-root start srvr.cmd and shutdown srvr.cmd |
| REF.12 | scripts/publish_github.py and scripts/README.md |

Paths REF.3–REF.10 are relative to depi_flight_pipeline. The public source contains code and approved synthetic assets; installed applications, runtime images/volumes, local caches and private credentials are intentionally excluded. Reproduction follows the component/deployment guides, including the Talend standalone export prerequisite.

## Live Entry Points

Portal: https://rahhal-depi-616e6bab.belgiumcentral.cloudapp.azure.com

Report: https://app.fabric.microsoft.com/groups/me/reports/bb96598a-51a1-4f0e-8bb6-c3f849f31478

The portal needs private credentials and a running VM. The report needs Power BI account/workspace access. Neither access secret is included in this public handover. The GitHub source link is publicly readable without granting write permission.

## Document Control

Rahhal Flight Platform – Solution Architecture. Version 1.0. Baseline: 8 December 2026. Prepared for DEPI initiative review. Accountable owner: Ahmed Mosaad, Team Leader. The supplied Architecture Document template controls layout and headings; its illustrative architecture is replaced with the implemented project. No formal approval date or signature has been invented.
