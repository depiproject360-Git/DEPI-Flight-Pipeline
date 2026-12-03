"""Read back the eight reference Hive tables against their source CSV counts.

Run with spark-submit using the same HDFS and Hive options as the batch DAG.
This covers domestic samples and international synthetic reference inputs.
"""

from pyspark.sql import SparkSession

from batch_process_hive import TABLES, HDFS_INPUT


def main():
    spark = SparkSession.builder.appName("DEPI Flight Hive Validation").enableHiveSupport().getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    try:
        TABLES['international_flight']=TABLES['flight']
        TABLES['international_passenger']=TABLES['passenger']
        for name, schema in TABLES.items():
            table = spark.table(f"flight_data.{name}")
            expected_columns = [field.name for field in schema.fields]
            if table.columns != expected_columns:
                raise ValueError(f"{name}: unexpected columns {table.columns}")
            count = table.count()
            expected=spark.read.option('header','true').schema(schema).csv(f'{HDFS_INPUT}/{name}.csv').count()
            if count != expected:
                raise ValueError(f"{name}: expected {expected} source rows, got {count}")
            print(f"VERIFIED flight_data.{name}: {count} rows")
        print("All bundled and international tables passed Hive readback validation.")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
