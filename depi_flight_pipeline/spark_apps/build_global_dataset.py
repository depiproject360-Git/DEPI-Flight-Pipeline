"""International synthetic booking lifecycles, distributed HDFS readback and BI serving.

No personal information, genuine reservations, live fares or money movement.
"""
import argparse
import csv
import io
import json
import os
from pathlib import Path
import re
import time


def residue_count(rows, residue, modulus=100):
    return max(0, (rows+modulus-1-residue)//modulus)


def expected_counts(rows):
    if rows < 1:
        raise ValueError('rows must be positive')
    cancelled=sum(residue_count(rows,r) for r in range(82,90))
    return dict(bookings=rows,cancelled=cancelled,confirmed=sum(residue_count(rows,r) for r in range(82)),
        pending=sum(residue_count(rows,r) for r in range(90,95)),failed=sum(residue_count(rows,r) for r in range(95,98)),
        expired=sum(residue_count(rows,r) for r in range(98,100)),
        bronze_events=2*rows+2*cancelled+residue_count(rows,0,20),
        unique_events=2*rows+2*cancelled)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rows',type=int,default=5000000)
    parser.add_argument('--partitions',type=int,default=16)
    parser.add_argument('--run-id',required=True)
    args=parser.parse_args()
    expected=expected_counts(args.rows)
    if not 1<=args.partitions<=512 or not re.fullmatch(r'[a-z][a-z0-9_]{0,47}',args.run_id):
        parser.error('Invalid partitions/run-id')
    from pyspark.sql import SparkSession, Window, functions as F, types as T
    from build_booking_mart import local_csv
    spark=SparkSession.builder.appName('Rahhal Global Synthetic Booking Lake').enableHiveSupport().getOrCreate()
    spark.sparkContext.setLogLevel('WARN')
    spark.conf.set('spark.sql.shuffle.partitions',str(args.partitions))
    spark.conf.set('spark.sql.session.timeZone','UTC')
    started=time.monotonic()
    base='hdfs://namenode:9000/user/hive/warehouse/global_booking_runs/'+args.run_id
    exports=Path('/opt/airflow/exports')
    report=exports/'global_runs'/args.run_id
    try:
        fs=spark._jvm.org.apache.hadoop.fs.FileSystem.get(spark._jsc.hadoopConfiguration())
        if fs.exists(spark._jvm.org.apache.hadoop.fs.Path(base)) or report.exists():
            raise ValueError('Run already exists; choose a new run-id. Existing data is preserved.')
        ref=Path('/opt/airflow/reference')
        flights=local_csv(spark,ref/'international_flight.csv',T._parse_datatype_string(
            'flight_id int,flight_number string,origin_airport_code string,destination_airport_code string'))
        fares=local_csv(spark,ref/'international_fares.csv',T._parse_datatype_string(
            'flight_id int,economy_egp long,business_egp long,distance_km int,duration_minutes int'))
        airports=local_csv(spark,ref/'global_airports.csv',T._parse_datatype_string(
            'airport_code string,country string,timezone string,region string'))
        n=flights.count()
        if n<20 or flights.select('flight_id').distinct().count()!=n:
            raise ValueError('Expected unique international route references')
        routes=(flights.join(fares,'flight_id').join(airports.selectExpr('airport_code as origin_airport_code',
            'country as origin_country','timezone as origin_timezone','region as origin_region'),'origin_airport_code')
            .join(airports.selectExpr('airport_code as destination_airport_code','country as destination_country',
            'timezone as destination_timezone','region as destination_region'),'destination_airport_code')
            .withColumn('route_slot',F.row_number().over(Window.orderBy('flight_id'))-1))
        if routes.count()!=n:
            raise ValueError('Orphan international route/airport/fare reference')
        ids=spark.range(args.rows,numPartitions=args.partitions)
        h=lambda salt,mod: F.pmod(F.xxhash64('id',F.lit(salt)),F.lit(mod))
        seed=(ids.withColumn('route_slot',F.when(h('demand',100)<60,h('route',min(24,n))).otherwise(h('route',n)).cast('int'))
            .join(F.broadcast(routes),'route_slot').drop('route_slot')
            .withColumn('booking_id',F.col('id')+1)
            .withColumn('passenger_key',F.concat(F.lit('synthetic:'),h('passenger',1000000)))
            .withColumn('travel_date',F.date_add(F.lit('2026-06-01').cast('date'),h('date',180).cast('int')))
            .withColumn('travel_month',F.date_format('travel_date','yyyy-MM'))
            .withColumn('lead_days',(h('lead',180)+1).cast('int'))
            .withColumn('booking_date',F.expr('date_sub(travel_date,lead_days)'))
            .withColumn('cabin',F.when(h('cabin',100)<80,'Economy').when(h('cabin',100)<95,'Premium Economy').otherwise('Business'))
            .withColumn('channel',F.when(h('channel',100)<65,'Web').when(h('channel',100)<90,'Mobile').otherwise('Agent'))
            .withColumn('currency',F.lit('EGP'))
            .withColumn('fare_minor',((F.when(F.col('cabin')=='Business',F.col('business_egp'))
                .when(F.col('cabin')=='Premium Economy',F.col('economy_egp')*1.5).otherwise(F.col('economy_egp')))
                *(85+h('price',41))).cast('long'))
            .withColumn('fare_amount',(F.col('fare_minor')/100).cast('decimal(16,2)'))
            .withColumn('departure_delay_minutes',F.when(h('delay',100)<75,h('delay_minutes',20)-5).otherwise(h('delay_minutes',161)+15))
            .withColumn('data_mode',F.lit('synthetic_international'))
            .withColumn('final_status',F.when(F.col('id')%100<82,'Confirmed').when(F.col('id')%100<90,'Cancelled')
                .when(F.col('id')%100<95,'Pending').when(F.col('id')%100<98,'Failed').otherwise('Expired')))
        expected_money=seed.agg(F.sum('fare_minor').alias('all_minor'),
            F.sum(F.when(F.col('final_status')=='Confirmed',F.col('fare_minor')).otherwise(0)).alias('paid_minor'),
            F.sum(F.when(F.col('final_status')=='Cancelled',F.col('fare_minor')).otherwise(0)).alias('refund_minor')).first().asDict()
        initial=seed.withColumn('event_version',F.lit(1)).withColumn('booking_status',F.lit('Pending')).withColumn('payment_state',F.lit('Pending'))
        outcome=(seed.withColumn('event_version',F.lit(2))
            .withColumn('booking_status',F.when(F.col('final_status')=='Cancelled','Confirmed').otherwise(F.col('final_status')))
            .withColumn('payment_state',F.when(F.col('final_status').isin('Confirmed','Cancelled'),'Paid').otherwise(F.col('final_status'))))
        cancellations=outcome.where("final_status='Cancelled'").withColumn('event_version',F.lit(3)).withColumn('booking_status',F.lit('Cancelled')).withColumn('payment_state',F.lit('RefundPending'))
        refunds=cancellations.withColumn('event_version',F.lit(4)).withColumn('payment_state',F.lit('Refunded'))
        events=(initial.unionByName(outcome).unionByName(cancellations).unionByName(refunds).unionByName(initial.where('id % 20=0'))
            .withColumn('event_id',F.concat_ws(':',F.lit(args.run_id),'booking_id','event_version')).drop('id','final_status'))
        # Avoid shuffling repeated geography strings across millions of events.
        # Flight metadata is joined back after booking-state deduplication.
        events=events.drop('flight_number','origin_airport_code','destination_airport_code',
            'origin_country','destination_country','origin_region','destination_region',
            'origin_timezone','destination_timezone','economy_egp','business_egp','distance_km','duration_minutes')
        events.coalesce(args.partitions).write.mode('errorifexists').partitionBy('travel_month').parquet(base+'/bronze')
        bronze=spark.read.parquet(base+'/bronze')
        counts=bronze.agg(F.count('*').alias('events'),F.countDistinct('event_id').alias('unique_events')).first()
        if counts.events!=expected['bronze_events'] or counts.unique_events!=expected['unique_events']:
            raise ValueError('Bronze counts/replay reconciliation failed')
        latest=(bronze.withColumn('rn',F.row_number().over(Window.partitionBy('booking_id').orderBy(F.desc('event_version'))))
            .where('rn=1').drop('rn'))
        latest=latest.join(F.broadcast(routes.drop('route_slot')),'flight_id')
        latest.coalesce(args.partitions).write.mode('errorifexists').partitionBy('travel_month').parquet(base+'/silver')
        saved=spark.read.parquet(base+'/silver')
        metrics=saved.agg(F.count('*').alias('bookings'),F.countDistinct('booking_id').alias('unique_bookings'),
            F.sum('fare_minor').alias('all_minor'),
            F.sum(F.when(F.col('payment_state')=='Paid',F.col('fare_minor')).otherwise(0)).alias('paid_minor'),
            F.sum(F.when(F.col('payment_state')=='Refunded',F.col('fare_minor')).otherwise(0)).alias('refund_minor'),
            F.countDistinct('flight_id').alias('routes'),F.countDistinct('origin_country').alias('origin_countries')).first().asDict()
        states={r.booking_status:r['count'] for r in saved.groupBy('booking_status').count().collect()}
        wanted={state:expected[key] for state,key in [('Confirmed','confirmed'),('Cancelled','cancelled'),('Pending','pending'),('Failed','failed'),('Expired','expired')] if expected[key]}
        if (metrics['bookings']!=args.rows or metrics['unique_bookings']!=args.rows or states!=wanted
            or any(metrics[k]!=v for k,v in expected_money.items()) or metrics['routes']!=n):
            raise ValueError('Silver persisted reconciliation failed: '+str(metrics)+str(states))
        gold=saved.groupBy('travel_month','flight_id','origin_airport_code','destination_airport_code',
            'origin_country','destination_country','origin_region','destination_region','booking_status','currency').agg(
            F.count('*').alias('bookings'),F.sum('fare_amount').alias('total_fares'),
            (F.sum(F.when(F.col('payment_state')=='Paid',F.col('fare_minor')).otherwise(0))/100).cast('decimal(20,2)').alias('collected_egp'),
            (F.sum(F.when(F.col('payment_state')=='Refunded',F.col('fare_minor')).otherwise(0))/100).cast('decimal(20,2)').alias('refunded_egp'))
        gold.write.mode('errorifexists').partitionBy('travel_month').parquet(base+'/gold')
        saved_gold=spark.read.parquet(base+'/gold')
        rows=saved_gold.orderBy('travel_month','flight_id','booking_status').limit(10001).collect()
        if (len(rows)>10000 or sum(r.bookings for r in rows)!=args.rows
            or sum(r.total_fares for r in rows)*100!=expected_money['all_minor']
            or sum(r.collected_egp for r in rows)*100!=expected_money['paid_minor']
            or sum(r.refunded_egp for r in rows)*100!=expected_money['refund_minor']):
            raise ValueError('Gold bounded serving reconciliation failed')
        spark.sql("CREATE DATABASE IF NOT EXISTS global_bookings LOCATION 'hdfs://namenode:9000/user/hive/warehouse/global_bookings.db'")
        for layer in ('bronze','silver','gold'):
            spark.sql(f"CREATE TABLE global_bookings.{layer}_{args.run_id} USING PARQUET LOCATION '{base}/{layer}'")
        content=fs.getContentSummary(spark._jvm.org.apache.hadoop.fs.Path(base))
        result=dict(status='PASS',run_id=args.run_id,rows=args.rows,partitions=args.partitions,
            expected=expected,actual=metrics,states=states,gold_groups=len(rows),hdfs_path=base,
            stored_bytes=content.getLength(),files=content.getFileCount(),elapsed_seconds=round(time.monotonic()-started,2),
            spark_master=spark.sparkContext.master,spark_version=spark.version,
            scope='Synthetic international distributed batch on a local Docker host; not genuine bookings or bank transactions.')
        report.mkdir(parents=True,exist_ok=False)
        (report/'validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        buffer=io.StringIO(newline='');writer=csv.writer(buffer,lineterminator='\n')
        writer.writerow(['run_id']+saved_gold.columns)
        for r in rows: writer.writerow([args.run_id]+list(r))
        folder=exports/'global_powerbi';folder.mkdir(exist_ok=True)
        tmp=folder/(args.run_id+'.tmp');tmp.write_text(buffer.getvalue(),encoding='utf-8');os.replace(tmp,folder/'global_gold.csv')
        print(json.dumps(result),flush=True)
    finally:
        spark.stop()


if __name__=='__main__': main()
