"""Read back the six demo Hive tables and verify their expected sample row counts.

Run with spark-submit using the same HDFS and Hive options as the batch DAG.
This check is for the bundled four-row samples, not a production dataset.
"""

from pyspark.sql import SparkSession

from batch_process_hive import TABLES


def main():
    spark = SparkSession.builder.appName("DEPI Flight Hive Validation").enableHiveSupport().getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    try:
        for name, schema in TABLES.items():
            table = spark.table(f"flight_data.{name}")
            expected_columns = [field.name for field in schema.fields]
            if table.columns != expected_columns:
                raise ValueError(f"{name}: unexpected columns {table.columns}")
            count = table.count()
            if count != 4:
                raise ValueError(f"{name}: expected 4 demo rows, got {count}")
            print(f"VERIFIED flight_data.{name}: {count} rows")
        print("All six demo tables passed Hive readback validation.")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
