"""Persist Kafka bookings to HDFS with checkpoints. Legacy filename retained."""
import json
import os
import signal
import time
from pathlib import Path

from pyspark.sql import SparkSession, functions as F
from booking_events import BOOKING_SCHEMA, CHECKPOINT_PATH, STREAM_PATH


def main():
    Path("/tmp/streaming_status.json").unlink(missing_ok=True)
    spark = SparkSession.builder.appName("FlightBookingHDFSSink").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    spark.conf.set("spark.sql.session.timeZone", "UTC")
    stopping = False

    def stop(_signum, _frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    source = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", os.environ.get("KAFKA_BROKER", "kafka:9092"))
        .option("subscribe", os.environ.get("KAFKA_TOPIC", "flight_bookings"))
        .option("startingOffsets", "earliest")
        .option("failOnDataLoss", "true")
        .option("maxOffsetsPerTrigger", "1000").load()
    )
    parsed = source.select(
        F.from_json(F.col("value").cast("string"), BOOKING_SCHEMA).alias("data"),
        F.col("value").cast("string").alias("raw_payload"),
        F.col("topic").alias("kafka_topic"), F.col("partition").alias("kafka_partition"),
        F.col("offset").alias("kafka_offset"), F.col("timestamp").alias("kafka_timestamp"),
    ).select("data.*", "raw_payload", "kafka_topic", "kafka_partition", "kafka_offset", "kafka_timestamp")
    valid = (
        F.col("event_id").isNotNull() & (F.length("event_id") > 0)
        & F.col("booking_id").isNotNull() & F.col("scheduled_departure").isNotNull()
        & F.col("age").between(0, 120)
        & (F.col("origin_airport_code") != F.col("destination_airport_code"))
    )
    events = parsed.withColumn("ingestion_timestamp", F.current_timestamp()).withColumn(
        "is_valid", F.coalesce(valid, F.lit(False))
    )
    query = (
        events.writeStream.format("parquet").option("path", STREAM_PATH)
        .option("checkpointLocation", CHECKPOINT_PATH)
        .queryName("flight_bookings_to_hdfs").trigger(processingTime="10 seconds").start()
    )
    print(f"Streaming started: {STREAM_PATH}; checkpoint={CHECKPOINT_PATH}", flush=True)
    last_batch = None
    try:
        while not stopping:
            if query.awaitTermination(5):
                raise RuntimeError("Streaming query terminated unexpectedly")
            progress = query.lastProgress or {}
            status = {
                "updated_at": time.time(), "active": query.isActive,
                "batch_id": progress.get("batchId"), "num_input_rows": progress.get("numInputRows", 0),
            }
            Path("/tmp/streaming_status.json").write_text(json.dumps(status), encoding="utf-8")
            if progress and progress.get("batchId") != last_batch:
                last_batch = progress["batchId"]
                print(json.dumps(status), flush=True)
    finally:
        query.stop()
        spark.stop()


if __name__ == "__main__":
    main()
