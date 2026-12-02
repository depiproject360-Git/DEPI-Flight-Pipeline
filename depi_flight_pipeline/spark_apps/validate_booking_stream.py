"""Verify a bounded producer run reached Hive once per event and Kafka offset."""
import argparse
import time
from pyspark.sql import SparkSession, functions as F
from booking_events import OUTPUT_SCHEMA, TABLE_NAME


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--expected", required=True, type=int)
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    spark = SparkSession.builder.appName("Validate Kafka to Hive").enableHiveSupport().getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    try:
        deadline = time.monotonic() + args.timeout
        while True:
            spark.catalog.refreshTable(TABLE_NAME)
            table = spark.table(TABLE_NAME)
            if table.columns != OUTPUT_SCHEMA.fieldNames():
                raise AssertionError(f"Unexpected event table columns: {table.columns}")
            rows = table.filter(F.col("run_id") == args.run_id)
            result = rows.agg(
                F.count("*").alias("total"), F.countDistinct("event_id").alias("unique_events"),
                F.countDistinct("kafka_topic", "kafka_partition", "kafka_offset").alias("unique_offsets"),
                F.sum(F.when(F.col("is_valid"), 1).otherwise(0)).alias("valid"),
            ).first().asDict()
            print(f"run_id={args.run_id}: {result}", flush=True)
            if result["total"] >= args.expected:
                assert all(value == args.expected for value in result.values()), result
                print(f"VERIFIED Kafka -> HDFS -> Hive: {args.expected} valid events, no duplicated IDs or offsets")
                break
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Expected {args.expected} events, got {result}")
            time.sleep(5)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
