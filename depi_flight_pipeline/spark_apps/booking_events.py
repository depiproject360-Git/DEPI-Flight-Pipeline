"""Shared Kafka event contract and external Hive table registration."""
from pyspark.sql.types import (
    BooleanType, IntegerType, LongType, StringType, StructField, StructType, TimestampType,
)

STREAM_PATH = "hdfs://namenode:9000/data/flight_bookings_stream/events"
CHECKPOINT_PATH = "hdfs://namenode:9000/checkpoints/flight_bookings_stream_v1"
TABLE_NAME = "flight_data.booking_events"

BOOKING_SCHEMA = StructType([
    StructField("event_id", StringType()), StructField("run_id", StringType()),
    StructField("booking_id", LongType()), StructField("passenger_id", IntegerType()),
    StructField("first_name", StringType()), StructField("last_name", StringType()),
    StructField("gender", StringType()), StructField("age", IntegerType()),
    StructField("flight_number", StringType()), StructField("carrier_name", StringType()),
    StructField("origin_airport_code", StringType()), StructField("destination_airport_code", StringType()),
    StructField("scheduled_departure", TimestampType()), StructField("flight_status", StringType()),
])
OUTPUT_SCHEMA = StructType(BOOKING_SCHEMA.fields + [
    StructField("raw_payload", StringType()), StructField("kafka_topic", StringType()),
    StructField("kafka_partition", IntegerType()), StructField("kafka_offset", LongType()),
    StructField("kafka_timestamp", TimestampType()), StructField("ingestion_timestamp", TimestampType()),
    StructField("is_valid", BooleanType()),
])


def register_table(spark):
    spark.sql("CREATE DATABASE IF NOT EXISTS flight_data")
    columns = ", ".join(f"{field.name} {field.dataType.simpleString()}" for field in OUTPUT_SCHEMA)
    spark.sql(f"CREATE TABLE IF NOT EXISTS {TABLE_NAME} ({columns}) USING PARQUET LOCATION '{STREAM_PATH}'")
    spark.catalog.refreshTable(TABLE_NAME)
