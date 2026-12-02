# Kafka and streaming in the flight pipeline

Maintained for the DEPI team. This integration extends the batch demonstration
with synthetic Kafka booking events. The batch tables and landing event table
share the `flight_data` Hive database. The later
[analytics extension](analytics_integration.md) builds a separate `flight_analytics`
star, reference-based new bookings, external weather and a PostgreSQL serving
snapshot. Legacy random US events retain their original attributes and unknown
ticket/payment values instead of being falsely matched to Egyptian references.

## Data flow

```text
booking-producer -> Kafka flight_bookings -> flight-streaming -> HDFS Parquet
                                                            -> Hive booking_events
CSV -> HDFS -> load_flight_tables -> register_streamed_bookings
                -> fetch_airport_weather -> prepare_booking_reference
                -> build_booking_mart -> publish_analytics
```

The long-running producer and consumer are Docker Compose services. Airflow
orchestrates finite batch work and registers the streaming files as a Hive table;
it does not run an unending stream as a daily task. Once the table is registered,
new Spark SQL sessions can read subsequently committed event files without
waiting for the next daily DAG. Refresh the table in a long-lived session.

## Dependencies and services

Use Docker Desktop with Linux containers and the project Compose configuration.
The tested stack uses Kafka 3.9.1 in single-node KRaft mode, Spark 3.5.1 with
Scala 2.12, Hive 3.1.3, and Airflow 2.9.1. Kafka does not require ZooKeeper here.
The streaming image extends the Airflow image through a Compose build context;
build using Compose rather than a standalone Dockerfile invocation.

The streaming image installs `kafka-python==2.2.21` and these pinned connector jars:

| Artifact | Version |
|---|---|
| spark-sql-kafka-0-10_2.12 | 3.5.1 |
| spark-token-provider-kafka-0-10_2.12 | 3.5.1 |
| kafka-clients | 3.4.1 |
| commons-pool2 | 2.11.1 |
| jsr305 | 3.0.0 |

The jar list follows the published Spark connector POM, with the remaining
runtime dependencies supplied by PySpark. Downloads and repository checksum
checks happen at image build time. The stream does not resolve Maven dependencies
on each start. See [Spark's connector guide](https://downloads.apache.org/spark/docs/3.5.1/structured-streaming-kafka-integration.html)
and [Kafka's single-node example](https://github.com/apache/kafka/blob/3.9.1/docker/examples/docker-compose-files/single-node/plaintext/docker-compose.yml).

The worker has two cores. Streaming uses one core and a 512 MiB executor;
each Airflow job uses the other core. The demo is single-node and uses plaintext
listeners. Kafka's host listener is bound to `127.0.0.1:19092`.

## Input contract and output

`producers/producer.py` creates synthetic bookings as UTF-8 JSON. Each message
has an event UUID, a run ID, a 64-bit booking ID, passenger attributes, carrier,
flight number, different origin and destination airports, a UTC scheduled
departure timestamp, and booking status. New version-2 events use reference
flights/passengers/tickets and include flight_id, ticket_id, payment_id, fare_amount,
currency, booking_timestamp and contract_version in raw_payload. Reference flight
departures are historical demo dates; booking creation is recorded now. The
message key is the event ID. The legacy landing payload remains supported:

```json
{
  "event_id": "synthetic-example-1",
  "run_id": "demo",
  "booking_id": 1001,
  "passenger_id": 5001,
  "first_name": "Alex",
  "last_name": "Smith",
  "gender": "M",
  "age": 30,
  "flight_number": "DE123",
  "carrier_name": "Delta",
  "origin_airport_code": "JFK",
  "destination_airport_code": "LAX",
  "scheduled_departure": "2026-11-23T12:00:00.000000Z",
  "flight_status": "Confirmed"
}
```

The producer uses broker acknowledgements, idempotent production within a
producer session, retries, and explicit failure exit codes. Defaults are one
event every five seconds and unlimited events. `PRODUCER_COUNT`,
`PRODUCER_INTERVAL_SECONDS`, and `PRODUCER_RUN_ID` support bounded verification.

The consumer keeps all payload fields and adds raw JSON, topic, partition,
offset, Kafka timestamp, ingestion timestamp, and `is_valid`. Its initial quality
checks require an event ID, booking ID, parsed departure, age 0 to 120, and
different airports. Invalid messages remain in the same table with
`is_valid=false`; filter that column for clean analytics. These checks are not
a full business validation of bookings or referential integrity.

| Item | Location |
|---|---|
| Kafka topic | flight_bookings, one partition, replication factor 1 |
| Kafka storage | kafka-data Docker named volume |
| Event data | hdfs://namenode:9000/data/flight_bookings_stream/events |
| Checkpoint | hdfs://namenode:9000/checkpoints/flight_bookings_stream_v1 |
| Hive table | flight_data.booking_events |

Parquet output and checkpoints are separate. `earliest` applies on the first
start; subsequent starts recover offsets from the checkpoint. Kafka retention
is limited to 24 hours and 64 MiB per partition, with 16 MiB log segments.
`failOnDataLoss=true` makes unavailable required offsets an error rather than
silently skipping them. Preserve Kafka's volume and the HDFS data/checkpoint
volumes together. Deleting a checkpoint while retaining output can replay data.

## Run and inspect

From the flight project root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_flight_pipeline.ps1
```

Trigger `hdfs_to_hive_batch_pipeline` in [Airflow](http://localhost:8080). The graph
starts with `load_flight_tables >> register_streamed_bookings`, followed by the
four analytics tasks shown above. The second task creates an
external Parquet table with an explicit schema and prints total, valid and
invalid counts. It never overwrites the event files.

From `airflow/`, inspect the running services and recent activity:

```powershell
docker compose ps
docker compose logs --tail 20 booking-producer flight-streaming
docker compose exec -T kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --describe --topic flight_bookings
docker compose exec -T namenode hdfs dfs -ls /data/flight_bookings_stream/events
```

The producer prints `ACK` with partition and offset. The consumer prints batch
IDs and input counts. Health checks require fresh producer acknowledgements or
an active streaming loop, rather than just a container process. Health status
alone does not prove delivery to Hive.

## Validate the complete path

From the flight project root while services are running:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\validate_streaming.ps1
```

The script generates a unique run ID, sends 10 acknowledged messages, triggers
the DAG and waits for success. A separate Spark application reads Hive and checks
the exact event count, validity flags, distinct event IDs and distinct Kafka
topic/partition/offset combinations. It then stops only the consumer, sends five
more messages while the consumer is offline, resumes it with the existing
checkpoint, and expects exactly 15 matching events. It leaves the consumer
running even if sending the second group fails. Success prints `PASS` and the
run ID. Tests use synthetic data and retain their records for inspection.

## Limits

The event table remains a streaming landing table; the separate analytics
extension builds the booking star without overwriting these event files.
The restart check covers orderly consumer downtime and recovery; it does not
prove fault tolerance under every broker failure or a global exactly-once
guarantee across arbitrary producers. See the analytics guide for the verified
weather/star/PostgreSQL snapshot and the remaining Power BI Desktop and Talend
Studio checks. Historical reports describe their dated states; the current
operation includes the expanded DAG.

## Verified execution on 23 November 2026

Image construction and its dependency check passed. Kafka, the continuous
consumer and the continuous producer ran successfully with the existing batch
services. The original integrated DAG succeeded for both landing tasks. The later
six-task DAG success and serving validation are recorded in the analytics guide.

`scripts/validate_streaming.ps1` exited with code 0 for run
`stream_check_b9f37dcd57c44f98899bc4c9e9203859`. The independent Hive check first
found 10 valid events, then found exactly 15 after the consumer was stopped,
five events were acknowledged while it was offline, and the consumer resumed.
Final counts were total=15, unique event IDs=15, unique Kafka offsets=15, valid=15.
These counts apply to the test run, not to the whole continuously growing table.

Evidence is retained locally in `logs/flight_streaming_integration_validation.log`,
`logs/flight_streaming_build.log`, and the Airflow task logs. Source syntax,
Compose configuration, local documentation links and `git diff --check` also
passed. The original six-table batch load succeeded alongside the running stream.

## Validation timeout and pre-recovery resume

`validate_streaming.ps1` now accepts `-TimeoutSeconds` (default 1800) for waiting
on its DAG. If a previous invocation timed out **before** the initial ten-event
readback and before stopping the consumer, resume that existing run with
`-ResumeRunId stream_check_<32 hex characters>`. It does not send another initial
ten events or create another DAG run. Do not resume after the five-event recovery
phase has begun; the exact expected counts intentionally reject duplicated tests.
See [25 November runtime evidence](full_runtime_validation_20261125.md).
