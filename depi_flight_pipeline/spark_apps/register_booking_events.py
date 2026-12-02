"""Expose committed streaming Parquet files as an external Hive table."""
from pyspark.sql import SparkSession
from booking_events import TABLE_NAME, register_table


def main():
    spark = SparkSession.builder.appName("Register Flight Booking Events").enableHiveSupport().getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    try:
        register_table(spark)
        total = spark.table(TABLE_NAME).count()
        valid = spark.table(TABLE_NAME).filter("is_valid").count()
        print(f"Registered {TABLE_NAME}: total={total}, valid={valid}, invalid={total - valid}")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
