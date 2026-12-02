"""Distributed synthetic payment lifecycle benchmark; no card data or live charges.

Spark expressions generate events without driver-side row generation. Readback
checks reconcile HDFS Bronze/Silver/Gold before publishing bounded BI aggregates.
"""
import argparse
import csv
import io
import json
import os
import re
import time
from pathlib import Path


def residue_count(rows, residue, modulus=10):
    return max(0, (rows + modulus - 1 - residue) // modulus)


def expected_counts(rows):
    if rows < 1:
        raise ValueError('rows must be positive')
    refunds = residue_count(rows, 0)
    return dict(bookings=rows, refunded=refunds, expired=residue_count(rows, 1),
                failed=residue_count(rows, 2), paid=rows-sum(residue_count(rows, r) for r in (0, 1, 2)),
                unique_events=2*rows+2*refunds, duplicate_events=residue_count(rows, 0, 20))


def expected_money(rows, residues):
    # Pattern repeats every lcm(4,10)=20; amounts use integer piastres.
    return sum(residue_count(rows, r, 20)*(320000 if r % 4 == 0 else 150000)
               for r in range(20) if r % 10 in residues)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rows', type=int, default=1000000)
    parser.add_argument('--partitions', type=int, default=8)
    parser.add_argument('--run-id', required=True)
    args=parser.parse_args()
    expected=expected_counts(args.rows)
    if not 1 <= args.partitions <= 512 or not re.fullmatch(r'[a-z][a-z0-9_]{0,47}', args.run_id):
        parser.error('Invalid partitions or run-id')
    from pyspark.sql import SparkSession, Window, functions as F
    spark=SparkSession.builder.appName('Payment Lifecycle Scale Validation').enableHiveSupport().getOrCreate()
    spark.sparkContext.setLogLevel('WARN')
    spark.conf.set('spark.sql.shuffle.partitions', str(args.partitions))
    spark.conf.set('spark.sql.session.timeZone', 'UTC')
    started=time.monotonic()
    base='hdfs://namenode:9000/user/hive/warehouse/payment_scale_runs/'+args.run_id
    report=Path('/opt/airflow/exports/payment_scale_runs')/args.run_id
    try:
        fs=spark._jvm.org.apache.hadoop.fs.FileSystem.get(spark._jsc.hadoopConfiguration())
        if fs.exists(spark._jvm.org.apache.hadoop.fs.Path(base)) or report.exists():
            raise ValueError('Run exists; choose a new run-id')
        seed=(spark.range(args.rows, numPartitions=args.partitions)
              .withColumn('booking_id', F.col('id')+1)
              .withColumn('payment_id', F.concat(F.lit(args.run_id+':'), F.col('booking_id')))
              .withColumn('payment_method', F.when(F.col('id')%2==0, 'Card').otherwise('Cash'))
              .withColumn('amount_minor', F.when(F.col('id')%4==0, 320000).otherwise(150000).cast('long'))
              .withColumn('currency', F.lit('EGP')).withColumn('payment_mode', F.lit('synthetic_scale'))
              .withColumn('event_date', F.date_add(F.lit('2026-01-01').cast('date'), (F.col('id')%28).cast('int')))
              .withColumn('event_version', F.lit(1)).withColumn('payment_state', F.lit('Pending'))
              .withColumn('booking_status', F.lit('Pending')))
        outcomes=(seed.withColumn('event_version', F.lit(2))
                  .withColumn('payment_state', F.when(F.col('id')%10==1, 'Expired').when(F.col('id')%10==2, 'Failed').otherwise('Paid'))
                  .withColumn('booking_status', F.when(F.col('id')%10==1, 'Cancelled').when(F.col('id')%10==2, 'Pending').otherwise('Confirmed')))
        refunds=seed.where('id % 10 = 0').withColumn('event_version', F.lit(3)).withColumn('payment_state', F.lit('RefundPending')).withColumn('booking_status', F.lit('Cancelled'))
        refunded=refunds.withColumn('event_version', F.lit(4)).withColumn('payment_state', F.lit('Refunded'))
        events=seed.unionByName(outcomes).unionByName(refunds).unionByName(refunded).unionByName(seed.where('id % 20 = 0'))
        events=events.withColumn('event_id', F.concat_ws(':', 'payment_id', 'event_version')).drop('id')
        events.repartition(args.partitions, 'event_date').write.mode('errorifexists').partitionBy('event_date').parquet(base+'/bronze')
        bronze=spark.read.parquet(base+'/bronze')
        counts=bronze.agg(F.count('*').alias('events'), F.countDistinct('event_id').alias('unique_events')).first()
        if counts.events != expected['unique_events']+expected['duplicate_events'] or counts.unique_events != expected['unique_events']:
            raise ValueError('Bronze reconciliation failed')
        latest=bronze.withColumn('rn', F.row_number().over(Window.partitionBy('booking_id').orderBy(F.desc('event_version')))).where('rn=1').drop('rn')
        latest.repartition(args.partitions, 'event_date').write.mode('errorifexists').partitionBy('event_date').parquet(base+'/silver')
        saved=spark.read.parquet(base+'/silver')
        metrics=saved.agg(F.count('*').alias('bookings'), F.countDistinct('booking_id').alias('unique_bookings'),
                         F.sum(F.when(F.col('payment_state')=='Paid', F.col('amount_minor')).otherwise(0)).alias('collected_minor'),
                         F.sum(F.when(F.col('payment_state')=='Refunded', F.col('amount_minor')).otherwise(0)).alias('refunded_minor')).first().asDict()
        states={r.payment_state:r['count'] for r in saved.groupBy('payment_state').count().collect()}
        expected_states={state:expected[key] for state,key in [('Paid','paid'),('Refunded','refunded'),('Expired','expired'),('Failed','failed')] if expected[key]}
        collected=expected_money(args.rows, range(3,10)); refunded_money=expected_money(args.rows, (0,))
        if (metrics['bookings'] != args.rows or metrics['unique_bookings'] != args.rows or states != expected_states
                or metrics['collected_minor'] != collected or metrics['refunded_minor'] != refunded_money):
            raise ValueError('Silver payment reconciliation failed: '+str(metrics)+str(states))
        gold=saved.groupBy('event_date','payment_method','payment_state','payment_mode','currency').agg(
            F.count('*').alias('bookings'), F.sum('amount_minor').alias('amount_minor'))
        gold.write.mode('errorifexists').partitionBy('event_date').parquet(base+'/gold')
        saved_gold=spark.read.parquet(base+'/gold')
        rows=saved_gold.orderBy('event_date','payment_method','payment_state').limit(10001).collect()
        if len(rows)>10000 or sum(r.bookings for r in rows)!=args.rows or sum(r.amount_minor for r in rows if r.payment_state=='Paid')!=collected:
            raise ValueError('Gold payment reconciliation failed')
        spark.sql("CREATE DATABASE IF NOT EXISTS payment_scale LOCATION 'hdfs://namenode:9000/user/hive/warehouse/payment_scale.db'")
        for layer in ('bronze','silver','gold'):
            spark.sql(f"CREATE TABLE payment_scale.{layer}_{args.run_id} USING PARQUET LOCATION '{base}/{layer}'")
        summary=fs.getContentSummary(spark._jvm.org.apache.hadoop.fs.Path(base))
        result=dict(status='PASS',run_id=args.run_id,rows=args.rows,partitions=args.partitions,expected=expected,
                    bronze_events=counts.events,actual=metrics,states=states,gold_groups=len(rows),
                    hdfs_path=base,stored_bytes=summary.getLength(),files=summary.getFileCount(),
                    elapsed_seconds=round(time.monotonic()-started,2),spark_master=spark.sparkContext.master,
                    scope='Synthetic distributed batch benchmark. Not bank transactions, Kafka throughput, or production HA.')
        report.mkdir(parents=True,exist_ok=False)
        (report/'validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        folder=Path('/opt/airflow/exports/payment_powerbi');folder.mkdir(exist_ok=True)
        buffer=io.StringIO(newline='');writer=csv.writer(buffer,lineterminator='\n')
        writer.writerow(['run_id']+saved_gold.columns)
        for row in rows: writer.writerow([args.run_id]+list(row))
        temporary=folder/(args.run_id+'.tmp');temporary.write_text(buffer.getvalue(),encoding='utf-8')
        os.replace(temporary,folder/'payment_gold.csv')
        print(json.dumps(result),flush=True)
    finally:
        spark.stop()


if __name__=='__main__': main()
