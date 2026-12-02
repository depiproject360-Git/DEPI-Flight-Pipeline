# Flight project review v03

Reviewed 29 November 2026. Scope: the flight component source, configuration,
reference ETL, portal, analytics publication, scale extension and documentation.
Independent desktop/video/sales components elsewhere in the repository are not
part of the flight review. Existing working changes were preserved.

## Findings and resulting behavior

| Priority | Finding | Result or remaining work |
|---|---|---|
| High for scale | The operational mart exports each table through a local driver CSV loop and caps it at 100,000 rows. Reference ingestion also expects small driver inputs. | Added a separate Spark/HDFS/Parquet scale path, avoiding raw driver collection. The original mart/Power BI publishing limit is retained; migrating it remains separate work. |
| High for production | Single worker/DataNode/broker, local demo credentials, plaintext links and no portal user authentication. | Documented local educational scope. No production availability/security claim; no unsolicited access or security configuration changes. |
| Medium | Accumulated small streaming files made prior full DAG runs slow. | New batch scale data is partitioned Parquet. Existing stream compaction and incremental mart processing remain outstanding; the benchmark does not claim to repair them. |
| Medium | Initial scale output under root-owned `/data` failed; initial Hive database creation used a driver-local default path. | Both output and Hive database locations now explicitly use the Airflow-owned HDFS warehouse. Final end-to-end scale run passed; failed logs remain locally. |
| Medium for presentation | Operational snapshot, continuous stream and scale-workload counts describe different populations. | v03 states each run/snapshot, synthetic provenance and serving boundary. The million-row run is not a Kafka throughput test or a new Power BI refresh. |
| Low | Desktop/document tooling can stall independently of pipeline execution. | Talend was imported/opened as DEPI_FLIGHT_V03. Native Word export stalled; final PDFs were rendered independently from matching Markdown through Chrome and inspected page by page. DOCX drafts are not the verified final format. |

## Executed checks

- Eleven reference/weather/scale-contract tests passed. Weather tests use
  fixtures/replay, not a fresh live API acquisition. Real packaged Java reference
  code executes in the reference tests.
- Seven documented portal integration tests passed in an isolated test database.
- Twenty Python component files parsed successfully. PowerShell scale helper
  parsed successfully and executed in the actual million-row run.
- Airflow `dags list-import-errors` returned `No data found` (no import errors).
- Existing Docker services were running; readiness alone was not treated as a
  pipeline success.
- Eight saved analytics CSV SHA256 values matched the manifest. Independent
  PostgreSQL readback matched all eight table counts, summary, eight foreign
  keys and batch seed values for snapshot `20261129T060119932162Z`.
- Million-booking scale run `scale_v03_20261129c` passed persisted Bronze,
  Silver and Gold reconciliation and external Hive table registration.

The current review does not claim a newly triggered full six-task operational
DAG, a new Power BI Desktop refresh, a new Talend Run/Build, a new Kafka restart
test or a physical second-PC deployment. Historical evidence for those paths
remains in the dated guides. The original operational data was not replaced by
the synthetic scale workload.

## Saved scale evidence

N=1,000,000 bookings; 1,100,000 events; 100,000 latest cancellations; zero
orphan flight IDs; exact fare sum 250,000,000 EGP; 56 aggregate groups. Spark
3.5.1 on `spark://spark-master:7077` used eight data partitions and one executor
core with 512 MiB, alongside the continuing stream. Application elapsed time
was 86.32 seconds; 87 HDFS files totalled 25,705,869 bytes. Bytes include saved
Parquet/support files, not original JSON size or replicated physical disk cost.
One data sample/compression pattern and one local run do not establish a general
throughput or latency guarantee.

Local logs are `.local-validation/reference_tests_v03.log`,
`.local-validation/portal_review_v03.log`, `.local-validation/snapshot_review_v03.json`
and `.local-validation/scale_v03_20261129c.log`. The application writes
`outputs/analytics/scale_runs/scale_v03_20261129c/validation.json`. Generated data,
environment files and local logs are ignored by Git.

## Deliverables

Use [v03 document index](deliverables/v03/README.md),
[scale operation guide](big_data_v03.md) and
[existing team setup handbook](team_handbook_ar.md).
The final PDFs contain eight project pages and six member-guide pages.
The prior portable image/volume ZIP is a dated frozen release and was not
rebuilt by this task.
