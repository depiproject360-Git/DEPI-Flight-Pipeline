"""Generate and validate a distributed synthetic booking workload on HDFS.

Independent scale path: never replaces the operational stream, mart or BI CSVs.
Uses Spark SQL expressions only, avoiding Python worker version coupling.
"""
import argparse
import json
import re
import time
from pathlib import Path


def expected_counts(rows):
    if rows < 1:
        raise ValueError('rows must be positive')
    # Every tenth booking has an explicit later cancellation event.
    return {'bookings': rows, 'updates': (rows + 9) // 10,
            'events': rows + (rows + 9) // 10}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rows', type=int, default=1_000_000)
    parser.add_argument('--partitions', type=int, default=8)
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    expected = expected_counts(args.rows)
    if not 1 <= args.partitions <= 512:
        parser.error('partitions must be between 1 and 512')
    if not re.fullmatch(r'[a-z][a-z0-9_]{0,47}', args.run_id):
        parser.error('run-id: lowercase letter followed by up to 47 letters/digits/underscores')
    from pyspark.sql import SparkSession, Window, functions as F
    started = time.monotonic()
    spark = SparkSession.builder.appName('Flight Distributed Scale Validation').enableHiveSupport().getOrCreate()
    spark.sparkContext.setLogLevel('WARN')
    spark.conf.set('spark.sql.session.timeZone', 'UTC')
    spark.conf.set('spark.sql.shuffle.partitions', str(args.partitions))
    base = 'hdfs://namenode:9000/user/hive/warehouse/flight_scale_runs/' + args.run_id
    report = Path('/opt/airflow/exports/scale_runs') / args.run_id
    try:
        fs = spark._jvm.org.apache.hadoop.fs.FileSystem.get(spark._jsc.hadoopConfiguration())
        if fs.exists(spark._jvm.org.apache.hadoop.fs.Path(base)) or report.exists():
            raise ValueError('Run already exists; choose a new run-id. Existing outputs are preserved.')
        # Four reference flights are real project references, not invented airline facts.
        flights = spark.read.option('header', True).csv('hdfs://namenode:9000/data/flight_bookings/flight.csv')
        flights = flights.select(F.col('flight_id').cast('int'), 'flight_number', 'carrier_name',
                                 'origin_airport_code', 'destination_airport_code')
        if flights.count() != 4 or flights.select('flight_id').distinct().count() != 4:
            raise ValueError('Scale generator expects the four unique bundled reference flights')
        flights = flights.withColumn('reference_slot', F.row_number().over(Window.orderBy('flight_id')) - 1)
        ids = spark.range(0, args.rows, numPartitions=args.partitions)
        seed = (ids.withColumn('booking_id', F.col('id') + 1)
                .withColumn('reference_slot', (F.col('id') % 4).cast('int'))
                .withColumn('travel_date', F.date_add(F.lit('2026-01-01').cast('date'), (F.col('id') % 28).cast('int')))
                .withColumn('fare_amount', ((F.col('id') % 4 + 1) * 100).cast('decimal(12,2)'))
                .withColumn('currency', F.lit('EGP'))
                .withColumn('source_system', F.lit('synthetic_scale'))
                .withColumn('booking_status', F.when(F.col('id') % 5 == 0, 'Pending').otherwise('Confirmed'))
                .withColumn('event_version', F.lit(1)))
        updates = seed.where('id % 10 = 0').withColumn('event_version', F.lit(2)).withColumn('booking_status', F.lit('Cancelled'))
        events = seed.unionByName(updates).withColumn('event_id', F.concat_ws('_', F.lit(args.run_id), 'booking_id', 'event_version'))
        # Partition pruning by date and bounded files, rather than collecting on driver.
        events.repartition(args.partitions, 'travel_date').write.mode('errorifexists').partitionBy('travel_date').parquet(base + '/bronze')
        bronze = spark.read.parquet(base + '/bronze')
        if bronze.count() != expected['events']:
            raise ValueError('Bronze event count mismatch')
        latest = (bronze.withColumn('rn', F.row_number().over(Window.partitionBy('booking_id').orderBy(F.desc('event_version'))))
                  .where('rn = 1').drop('rn', 'id'))
        fact = latest.join(F.broadcast(flights), 'reference_slot', 'left').drop('reference_slot')
        fact.repartition(args.partitions, 'travel_date').write.mode('errorifexists').partitionBy('travel_date').parquet(base + '/silver')
        saved = spark.read.parquet(base + '/silver')
        metrics = saved.agg(F.count('*').alias('bookings'), F.countDistinct('booking_id').alias('unique_bookings'),
                            F.sum(F.when(F.col('booking_status') == 'Cancelled', 1).otherwise(0)).alias('cancelled'),
                            F.sum('fare_amount').alias('total_fares'),
                            F.sum(F.when(F.col('flight_id').isNull(), 1).otherwise(0)).alias('orphans')).first().asDict()
        q, r = divmod(args.rows, 4)
        expected_fares = 1000 * q + 100 * r * (r + 1) // 2
        if (metrics['bookings'] != args.rows or metrics['unique_bookings'] != args.rows
                or metrics['cancelled'] != expected['updates'] or metrics['orphans'] != 0
                or metrics['total_fares'] != expected_fares):
            raise ValueError('Persisted silver reconciliation failed: ' + str(metrics))
        gold = saved.groupBy('travel_date', 'flight_id', 'booking_status').agg(
            F.count('*').alias('bookings'), F.sum('fare_amount').alias('total_fares'))
        gold.write.mode('errorifexists').partitionBy('travel_date').parquet(base + '/gold')
        saved_gold = spark.read.parquet(base + '/gold')
        totals = saved_gold.agg(F.sum('bookings'), F.sum('total_fares')).first()
        if totals[0] != args.rows or totals[1] != expected_fares:
            raise ValueError('Gold readback totals mismatch')
        spark.sql("CREATE DATABASE IF NOT EXISTS flight_scale LOCATION 'hdfs://namenode:9000/user/hive/warehouse/flight_scale.db'")
        for layer in ['bronze', 'silver', 'gold']:
            spark.sql(f"CREATE TABLE flight_scale.{layer}_{args.run_id} USING PARQUET LOCATION '{base}/{layer}'")
        summary = fs.getContentSummary(spark._jvm.org.apache.hadoop.fs.Path(base))
        result = dict(status='PASS', run_id=args.run_id, rows=args.rows, partitions=args.partitions,
                      expected=expected, actual=metrics, expected_total_fares=expected_fares,
                      gold_groups=saved_gold.count(), hdfs_path=base, stored_bytes=summary.getLength(),
                      files=summary.getFileCount(), elapsed_seconds=round(time.monotonic() - started, 2),
                      spark_master=spark.sparkContext.master, spark_version=spark.version,
                      scope='Synthetic distributed batch scale path; not Kafka throughput or production HA')
        report.mkdir(parents=True, exist_ok=False)
        (report / 'validation.json').write_text(json.dumps(result, default=str, indent=2), encoding='utf-8')
        from publish_scale_analytics import publish
        publish(spark, args.run_id)
        print(json.dumps(result, default=str), flush=True)
    finally:
        spark.stop()


if __name__ == '__main__':
    main()
