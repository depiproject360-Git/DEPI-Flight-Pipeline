from pyspark.sql import SparkSession
from pyspark.sql.types import (
    BooleanType,
    DateType,
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

HDFS_INPUT = "hdfs://namenode:9000/data/flight_bookings"
HIVE_METASTORE = "thrift://hive-metastore:9083"
WAREHOUSE = "hdfs://namenode:9000/user/hive/warehouse"

TABLES = {
    "airport": StructType(
        [
            StructField("airport_id", IntegerType(), False),
            StructField("airport_code", StringType(), False),
            StructField("airport_name", StringType(), True),
            StructField("city", StringType(), True),
            StructField("state", StringType(), True),
            StructField("country", StringType(), True),
            StructField("latitude", DoubleType(), True),
            StructField("longitude", DoubleType(), True),
        ]
    ),
    "date": StructType(
        [
            StructField("date_id", IntegerType(), False),
            StructField("calendar_date", DateType(), False),
            StructField("day_of_week", StringType(), True),
            StructField("day_of_month", IntegerType(), True),
            StructField("month_number", IntegerType(), True),
            StructField("month_name", StringType(), True),
            StructField("quarter", StringType(), True),
            StructField("year", IntegerType(), True),
            StructField("is_weekend", BooleanType(), True),
        ]
    ),
    "flight": StructType(
        [
            StructField("flight_id", IntegerType(), False),
            StructField("flight_number", StringType(), False),
            StructField("carrier_name", StringType(), True),
            StructField("carrier_code", StringType(), True),
            StructField("aircraft_type", StringType(), True),
            StructField("origin_airport_code", StringType(), True),
            StructField("destination_airport_code", StringType(), True),
            StructField("scheduled_departure_time", StringType(), True),
            StructField("actual_departure_time", StringType(), True),
            StructField("scheduled_arrival_time", StringType(), True),
            StructField("actual_arrival_time", StringType(), True),
            StructField("flight_status", StringType(), True),
        ]
    ),
    "passenger": StructType(
        [
            StructField("passenger_id", IntegerType(), False),
            StructField("first_name", StringType(), True),
            StructField("last_name", StringType(), True),
            StructField("gender", StringType(), True),
            StructField("age", IntegerType(), True),
            StructField("nationality", StringType(), True),
            StructField("loyalty_status", StringType(), True),
            StructField("has_complaints", BooleanType(), True),
        ]
    ),
    "ticket": StructType(
        [
            StructField("ticket_id", IntegerType(), False),
            StructField("booking_class", StringType(), True),
            StructField("seat_number", StringType(), True),
            StructField("fare_type", StringType(), True),
            StructField("baggage_allowance", StringType(), True),
        ]
    ),
    "weather": StructType(
        [
            StructField("weather_id", IntegerType(), False),
            StructField("airport_id", IntegerType(), False),
            StructField("date_id", IntegerType(), False),
            StructField("temperature_c", DoubleType(), True),
            StructField("precipitation_mm", DoubleType(), True),
            StructField("wind_speed_kph", IntegerType(), True),
            StructField("weather_condition", StringType(), True),
        ]
    ),
}


def main():
    spark = (
        SparkSession.builder.appName("DEPI Flight Batch Pipeline")
        .master("spark://spark-master:7077")
        .config("spark.hadoop.fs.defaultFS", "hdfs://namenode:9000")
        .config("spark.hadoop.hive.metastore.uris", HIVE_METASTORE)
        .config("spark.sql.warehouse.dir", WAREHOUSE)
        .enableHiveSupport()
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")

    spark.sql("CREATE DATABASE IF NOT EXISTS flight_data")
    spark.sql("USE flight_data")

    TABLES['international_flight'] = TABLES['flight']
    TABLES['international_passenger'] = TABLES['passenger']

    for table_name, schema in TABLES.items():
        csv_path = f"{HDFS_INPUT}/{table_name}.csv"
        dataframe = (
            spark.read.option("header", "true")
            .option("dateFormat", "yyyy-MM-dd")
            .schema(schema)
            .csv(csv_path)
        )
        dataframe.write.mode("overwrite").saveAsTable(f"flight_data.{table_name}")
        print(f"Loaded {dataframe.count()} rows into flight_data.{table_name}")

    spark.sql("SHOW TABLES IN flight_data").show(truncate=False)
    spark.stop()


if __name__ == "__main__":
    main()
