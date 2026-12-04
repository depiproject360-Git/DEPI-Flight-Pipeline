
"""Build a booking-grain star schema from reference CSVs and committed events.

New synthetic events use reference IDs; legacy events keep explicit unknowns.
Daily external weather is provenance-labelled and never substituted by samples.
"""
import csv
import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession, Window, functions as F, types as T
from booking_events import TABLE_NAME

REFERENCE = Path('/opt/airflow/reference')
EXPORT = Path('/opt/airflow/exports')
EVENT_STATE_ROOT = 'hdfs://namenode:9000/data/flight_bookings_stream/analytics_state'


def local_csv(spark, path, schema):
    """Reference files are small driver inputs, not worker-local filesystem paths."""
    with path.open(encoding='utf-8-sig', newline='') as source:
        rows = list(csv.DictReader(source))
    if not rows:
        raise ValueError(f'Empty reference input {path}')
    # Build a JVM Dataset directly: the stock Spark worker uses Python 3.8,
    # whereas the Airflow driver uses 3.12. SQL transformations need no Python workers.
    values = spark._jvm.java.util.ArrayList()
    for row in rows:
        values.add(json.dumps(row))
    dataset = spark._jsparkSession.createDataset(values, spark._jvm.org.apache.spark.sql.Encoders.STRING())
    raw = DataFrame(spark._jsparkSession.read().json(dataset), spark)
    return raw.select(*(F.col(field.name).cast(field.dataType).alias(field.name) for field in schema))


def export_frame(name, frame):
    # Guard the local demonstration export instead of collecting arbitrary volumes.
    count = frame.count()
    if count > 100000:
        raise ValueError('Local CSV export limit is 100000 rows per table; use a serving warehouse at scale')
    target = EXPORT / f'{name}.csv'
    staging = target.with_suffix('.csv.tmp')
    with staging.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(frame.columns)
        for row in frame.toLocalIterator():
            writer.writerow([value.isoformat() if hasattr(value, 'isoformat') else value for value in row])
    os.replace(staging, target)
    return dict(rows=count, sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                columns=[dict(name=f.name, spark_type=f.dataType.simpleString()) for f in frame.schema])


def read_event_batch(spark, incoming, state, mode):
    """Merge only new Kafka coordinates into the last committed latest state."""
    if mode == 'incremental':
        known = F.lit(False)
        newer = F.lit(False)
        for mark in state['offsets']:
            partition = ((F.col('kafka_topic') == mark['topic']) &
                         (F.col('kafka_partition') == mark['partition']))
            known = known | partition
            newer = newer | (partition & (F.col('kafka_offset') > mark['offset']))
        incoming = incoming.filter((~known) | newer)
    incoming = incoming.cache()
    incoming_count = incoming.count()
    offsets = {(m['topic'], m['partition']): m for m in
               (state['offsets'] if mode == 'incremental' else [])}
    for row in incoming.groupBy('kafka_topic', 'kafka_partition').agg(F.max('kafka_offset').alias('offset')).collect():
        if row.kafka_topic is None or row.kafka_partition is None or row.offset is None:
            raise ValueError('Missing Kafka source coordinates')
        offsets[(row.kafka_topic, row.kafka_partition)] = dict(
            topic=row.kafka_topic, partition=row.kafka_partition, offset=row.offset)
    events = incoming.filter('is_valid')
    if mode == 'incremental':
        events = spark.read.parquet(state['event_state_path']).unionByName(events)
    latest_window = Window.partitionBy('booking_id').orderBy(
        F.col('kafka_timestamp').desc(), F.col('kafka_partition').desc(),
        F.col('kafka_offset').desc(), F.col('event_id').desc())
    events = events.withColumn('_latest', F.row_number().over(latest_window)).filter('_latest=1').drop('_latest').cache()
    return events, list(offsets.values()), incoming_count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['full', 'incremental'], default='full')
    args = parser.parse_args()
    snapshot_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    state = json.loads((EXPORT/'committed_state.json').read_text(encoding='utf-8'))
    if args.mode == 'incremental' and not state:
        raise ValueError('No successful checkpoint. Run full first.')
    spark = SparkSession.builder.appName('Flight Booking Star Schema').enableHiveSupport().getOrCreate()
    spark.sparkContext.setLogLevel('WARN')
    spark.conf.set('spark.sql.session.timeZone', 'UTC')
    spark.conf.set('spark.sql.shuffle.partitions', '2')
    # Streaming commits many tiny Parquet files. Group more of them per scan
    # task; the separate distributed global generator keeps its own settings.
    spark.conf.set('spark.sql.files.maxPartitionBytes', str(512 * 1024 * 1024))
    EXPORT.mkdir(parents=True, exist_ok=True)
    try:
        # The streaming init service grants Airflow ownership of this parent.
        # Check/create the state root before scanning historical event files.
        state_root = spark._jvm.org.apache.hadoop.fs.Path(EVENT_STATE_ROOT)
        state_fs = state_root.getFileSystem(spark._jsc.hadoopConfiguration())
        state_fs.mkdirs(state_root)
        state_fs.access(state_root, spark._jvm.org.apache.hadoop.fs.permission.FsAction.WRITE)
        inputs = {
            'booking_ref': ('booking.csv', 'booking_id long, passenger_id int, flight_id int, ticket_id int, payment_id int, booking_timestamp timestamp, booking_status string, fare_amount decimal(12,2), currency string'),
            'passenger_ref': ('passenger.csv', 'passenger_id int, first_name string, last_name string, gender string, age int, nationality string, loyalty_status string, has_complaints boolean'),
            'flight_ref': ('flight.csv', 'flight_id int, flight_number string, carrier_name string, carrier_code string, aircraft_type string, origin_airport_code string, destination_airport_code string, scheduled_departure_time string, actual_departure_time string, scheduled_arrival_time string, actual_arrival_time string, flight_status string'),
            'ticket_ref': ('ticket.csv', 'ticket_id int, booking_class string, seat_number string, fare_type string, baggage_allowance string'),
            'payment_ref': ('payment.csv', 'payment_id int, payment_method string, payment_status string'),
            'airport_ref': ('airport_reference.csv', 'airport_code string, airport_name string, city string, country string, latitude double, longitude double, timezone string, region string'),
        }
        for view, (filename, ddl) in inputs.items():
            schema = T._parse_datatype_string(ddl)
            path = EXPORT / 'booking_prepared.csv' if view == 'booking_ref' else REFERENCE / filename
            frame = local_csv(spark, path, schema)
            extra = {'flight_ref': 'international_flight.csv', 'passenger_ref': 'international_passenger.csv'}.get(view)
            if extra and (REFERENCE / extra).exists():
                frame = frame.unionByName(local_csv(spark, REFERENCE / extra, schema))
            frame.createOrReplaceTempView(view)
        local_csv(spark, EXPORT/'international_booking_prepared.csv',
            T._parse_datatype_string(inputs['booking_ref'][1])).createOrReplaceTempView('international_booking_ref')
        weather_schema = T._parse_datatype_string('airport_code string, calendar_date date, temperature_c double, precipitation_mm double, wind_speed_kph double, weather_code int, weather_source string, fetched_at timestamp')
        local_csv(spark, EXPORT / 'weather_external.csv', weather_schema).createOrReplaceTempView('weather_source')
        spark.catalog.refreshTable(TABLE_NAME)
        events, offsets, incoming_count = read_event_batch(spark, spark.table(TABLE_NAME), state, args.mode)
        event_count = events.count()
        event_state_path = EVENT_STATE_ROOT + '/' + snapshot_id
        events.write.mode('errorifexists').parquet(event_state_path)
        events.createOrReplaceTempView('events')
        staged = spark.sql('''
            SELECT *,
              cast(get_json_object(raw_payload, '$.contract_version') as int) contract_version,
              cast(get_json_object(raw_payload, '$.flight_id') as int) ref_flight_id,
              cast(get_json_object(raw_payload, '$.ticket_id') as int) ref_ticket_id,
              cast(get_json_object(raw_payload, '$.payment_id') as int) ref_payment_id,
              cast(get_json_object(raw_payload, '$.fare_amount') as decimal(12,2)) fare_amount,
              get_json_object(raw_payload, '$.currency') currency,
              get_json_object(raw_payload, '$.payment_state') payment_state,
              get_json_object(raw_payload, '$.payment_method') transaction_payment_method,
              get_json_object(raw_payload, '$.payment_mode') payment_mode,
              cast(get_json_object(raw_payload, '$.booking_timestamp') as timestamp) booking_timestamp
            FROM events''')
        staged = staged.withColumn('rn', F.row_number().over(Window.partitionBy('booking_id').orderBy(
            F.col('kafka_timestamp').desc(), F.col('kafka_partition').desc(), F.col('kafka_offset').desc(), F.col('event_id').desc())))
        staged.filter('rn=1').drop('rn').createOrReplaceTempView('latest_events')
        # Validate v2 explicitly; do not silently convert malformed new references to unknowns.
        invalid = spark.sql('''SELECT count(*) n FROM latest_events e
            LEFT JOIN flight_ref f ON e.ref_flight_id=f.flight_id
            LEFT JOIN passenger_ref p ON e.passenger_id=p.passenger_id
            LEFT JOIN ticket_ref t ON e.ref_ticket_id=t.ticket_id
            LEFT JOIN payment_ref m ON e.ref_payment_id=m.payment_id
            WHERE e.contract_version=2 AND (f.flight_id IS NULL OR p.passenger_id IS NULL
              OR t.ticket_id IS NULL OR m.payment_id IS NULL OR e.fare_amount IS NULL
              OR e.fare_amount < 0 OR e.currency <> 'EGP' OR e.currency IS NULL
              OR e.booking_timestamp IS NULL OR e.flight_number <> f.flight_number
              OR (e.payment_state IS NOT NULL AND (
                e.payment_state NOT IN ('Pending','Paid','Failed','Expired','Cancelled','RefundPending','Refunded')
                OR e.transaction_payment_method IS NULL OR e.transaction_payment_method <> m.payment_method
                OR e.payment_mode IS NULL OR e.payment_mode <> 'sandbox'))
              OR (e.payment_state IS NULL AND (e.transaction_payment_method IS NOT NULL OR e.payment_mode IS NOT NULL))
              OR e.origin_airport_code <> f.origin_airport_code
              OR e.destination_airport_code <> f.destination_airport_code)''').first().n
        if invalid:
            raise ValueError(f'{invalid} v2 bookings violate the reference/business contract')

        spark.sql('''SELECT
            concat('batch:', cast(b.booking_id as string)) booking_key,
            b.booking_id, 'batch' source_system, 'reference_seed' run_id,
            concat('ref:', cast(b.passenger_id as string)) passenger_key,
            concat('ref:', cast(b.flight_id as string)) flight_key,
            b.ticket_id ticket_key, b.payment_id payment_key,
            b.booking_timestamp, b.booking_status, b.fare_amount, b.currency,
            cast(NULL as string) payment_state, cast(NULL as string) transaction_payment_method,
            'reference_seed' payment_mode,
            cast(NULL as string) event_id, cast(NULL as long) kafka_offset
          FROM booking_ref b
          UNION ALL
          SELECT concat('international:',cast(b.booking_id as string)),b.booking_id,
            'international_reference','global_reference_seed',
            concat('ref:',cast(b.passenger_id as string)),concat('ref:',cast(b.flight_id as string)),
            b.ticket_id,b.payment_id,b.booking_timestamp,b.booking_status,b.fare_amount,b.currency,
            cast(NULL as string),cast(NULL as string),'synthetic_international',cast(NULL as string),cast(NULL as long)
          FROM international_booking_ref b
          UNION ALL
          SELECT concat('kafka:', cast(booking_id as string)), booking_id, 'kafka', run_id,
            CASE WHEN contract_version=2 THEN concat('ref:', cast(passenger_id as string))
              ELSE concat('legacy:', sha2(concat_ws('|',cast(passenger_id as string),first_name,last_name,gender,cast(age as string)),256)) END,
            CASE WHEN contract_version=2 THEN concat('ref:',cast(ref_flight_id as string))
              ELSE concat('legacy:',sha2(concat_ws('|',flight_number,carrier_name,origin_airport_code,destination_airport_code,cast(scheduled_departure as string)),256)) END,
            CASE WHEN contract_version=2 THEN ref_ticket_id ELSE 0 END,
            CASE WHEN contract_version=2 THEN ref_payment_id ELSE 0 END,
            booking_timestamp, flight_status, fare_amount, currency,
            payment_state, transaction_payment_method, payment_mode, event_id, kafka_offset
          FROM latest_events''').createOrReplaceTempView('booking_base')

        dims = {}
        dims['dim_airport'] = spark.sql('SELECT airport_code airport_key, airport_name, city, country, latitude, longitude FROM airport_ref')
        dims['dim_passenger'] = spark.sql('''SELECT concat('ref:',cast(passenger_id as string)) passenger_key,
            passenger_id, first_name, last_name, gender, age, nationality, loyalty_status FROM passenger_ref
          UNION ALL SELECT DISTINCT concat('legacy:',sha2(concat_ws('|',cast(passenger_id as string),first_name,last_name,gender,cast(age as string)),256)),
            passenger_id,first_name,last_name,gender,age,'Unknown','Unknown'
          FROM latest_events WHERE contract_version IS NULL OR contract_version<>2''')
        dims['dim_ticket'] = spark.sql("SELECT ticket_id ticket_key, booking_class, seat_number, fare_type, baggage_allowance FROM ticket_ref UNION ALL SELECT 0,'Unknown','Unknown','Unknown','Unknown'")
        dims['dim_payment'] = spark.sql("SELECT payment_id payment_key, payment_method, payment_status FROM payment_ref UNION ALL SELECT 0,'Unknown','Unknown'")
        dims['dim_flight'] = spark.sql('''SELECT concat('ref:',cast(flight_id as string)) flight_key,
            flight_number,carrier_name,origin_airport_code,destination_airport_code,
            to_utc_timestamp(to_timestamp(scheduled_departure_time),coalesce(a.timezone,'Africa/Cairo')) scheduled_departure,
            to_utc_timestamp(to_timestamp(actual_departure_time),coalesce(a.timezone,'Africa/Cairo')) actual_departure,
            flight_status
          FROM flight_ref LEFT JOIN airport_ref a ON flight_ref.origin_airport_code=a.airport_code
          UNION ALL SELECT DISTINCT concat('legacy:',sha2(concat_ws('|',flight_number,carrier_name,origin_airport_code,destination_airport_code,cast(scheduled_departure as string)),256)),
            flight_number,carrier_name,origin_airport_code,destination_airport_code,
            scheduled_departure,cast(NULL as timestamp),'Unknown'
          FROM latest_events WHERE contract_version IS NULL OR contract_version<>2''')
        dims['dim_flight'].createOrReplaceTempView('flight_dimension')
        dims['dim_weather'] = spark.sql('''SELECT concat(airport_code,':',cast(calendar_date as string)) weather_key,
            airport_code,calendar_date,temperature_c,precipitation_mm,wind_speed_kph,
            weather_code,weather_source,fetched_at FROM weather_source
          UNION ALL SELECT 'Unknown',cast(NULL as string),cast(NULL as date),cast(NULL as double),
            cast(NULL as double),cast(NULL as double),cast(NULL as int),'Unknown',cast(NULL as timestamp)''')
        dims['dim_weather'].createOrReplaceTempView('weather_dimension')
        fact = spark.sql('''SELECT b.*, f.origin_airport_code origin_airport_key,
            f.destination_airport_code destination_airport_key,
            cast(date_format(from_utc_timestamp(f.scheduled_departure,coalesce(a.timezone,'Africa/Cairo')),'yyyyMMdd') as int) travel_date_key,
            to_date(from_utc_timestamp(f.scheduled_departure,coalesce(a.timezone,'Africa/Cairo'))) travel_date,
            coalesce(w.weather_key,'Unknown') weather_key,
            (w.weather_key IS NOT NULL) weather_available,
            (b.ticket_key<>0 AND b.payment_key<>0 AND b.fare_amount IS NOT NULL) details_complete,
            cast(1 as int) booking_count,
            cast(CASE WHEN b.booking_status='Cancelled' THEN 1 ELSE 0 END as int) cancelled_count,
            CASE WHEN b.currency='EGP' AND b.booking_status='Confirmed'
              AND (b.payment_state='Paid' OR (b.payment_state IS NULL AND b.payment_key=1))
              THEN b.fare_amount ELSE cast(0 as decimal(12,2)) END collected_amount_egp,
            CASE WHEN f.actual_departure IS NOT NULL AND f.flight_status='Completed'
              THEN (unix_timestamp(f.actual_departure)-unix_timestamp(f.scheduled_departure))/60.0 END departure_delay_minutes,
            cast(CASE WHEN f.actual_departure IS NOT NULL AND f.flight_status='Completed' THEN 1 ELSE 0 END as int) otp_eligible,
            cast(CASE WHEN f.flight_status='Completed' AND f.actual_departure IS NOT NULL
              AND (unix_timestamp(f.actual_departure)-unix_timestamp(f.scheduled_departure))<=900 THEN 1 ELSE 0 END as int) on_time_count
          FROM booking_base b JOIN flight_dimension f ON b.flight_key=f.flight_key
          LEFT JOIN airport_ref a ON a.airport_code=f.origin_airport_code
          LEFT JOIN weather_dimension w ON w.airport_code=f.origin_airport_code
            AND w.calendar_date=to_date(from_utc_timestamp(f.scheduled_departure,coalesce(a.timezone,'Africa/Cairo')))''').cache()
        dims['dim_date'] = fact.select('travel_date_key','travel_date').distinct().select(
            F.col('travel_date_key').alias('date_key'), F.col('travel_date').alias('calendar_date'),
            F.year('travel_date').alias('year'), F.month('travel_date').alias('month_number'),
            F.date_format('travel_date','MMMM').alias('month_name'), F.dayofmonth('travel_date').alias('day_of_month'))
        dims['fact_booking'] = fact
        validate_star(dims)
        manifest = dict(snapshot_id=snapshot_id, mode=args.mode,
                        parent_snapshot_id=state.get('snapshot_id'),
                        offsets=offsets, event_state_path=event_state_path,
                        incoming_events=incoming_count,
                        source_valid_events=event_count, grain='One latest row per source_system and booking_id',
                        weather_attribution='Open-Meteo ERA5 / Copernicus; daily reanalysis, not airport observations', tables={})
        spark.sql('CREATE DATABASE IF NOT EXISTS flight_analytics')
        for name, frame in dims.items():
            frame.write.mode('overwrite').saveAsTable(f'flight_analytics.{name}')
            manifest['tables'][name] = export_frame(name, spark.table(f'flight_analytics.{name}'))
        summary = fact.agg(F.count('*').alias('bookings'),F.sum('cancelled_count').alias('cancelled'),
                           F.sum('collected_amount_egp').alias('collected_egp'),
                           F.sum(F.col('weather_available').cast('int')).alias('weather_matched'),
                           F.sum(F.col('details_complete').cast('int')).alias('details_complete')).first().asDict()
        manifest['summary'] = {k:float(v) if hasattr(v,'as_tuple') else v for k,v in summary.items()}
        temp = EXPORT/'manifest.json.tmp'
        temp.write_text(json.dumps(manifest,indent=2),encoding='utf-8')
        os.replace(temp,EXPORT/'manifest.json')
        print('VERIFIED BOOKING MART '+json.dumps(manifest['summary']),flush=True)
    finally:
        spark.stop()


def validate_star(tables):
    fact = tables['fact_booking']
    n = fact.count()
    if n < 4 or fact.select('booking_key').distinct().count() != n:
        raise ValueError('Missing or duplicated fact booking keys')
    relations = [('passenger_key','dim_passenger','passenger_key'),('flight_key','dim_flight','flight_key'),
                 ('ticket_key','dim_ticket','ticket_key'),('payment_key','dim_payment','payment_key'),
                 ('origin_airport_key','dim_airport','airport_key'),('destination_airport_key','dim_airport','airport_key'),
                 ('travel_date_key','dim_date','date_key'),('weather_key','dim_weather','weather_key')]
    for foreign, table, primary in relations:
        dim = tables[table]
        if dim.select(primary).distinct().count()!=dim.count() or dim.filter(F.col(primary).isNull()).count():
            raise ValueError(f'Invalid dimension key: {table}')
        if fact.join(dim.select(F.col(primary).alias(foreign)), foreign,'left_anti').count():
            raise ValueError(f'Orphan fact foreign key: {foreign}')
    seed = fact.filter("source_system='batch'").agg(F.count('*').alias('n'),F.sum('fare_amount').alias('fare'),
             F.sum('cancelled_count').alias('cancelled'),F.sum('collected_amount_egp').alias('collected')).first()
    if (seed.n,float(seed.fare),seed.cancelled,float(seed.collected))!=(4,7600.0,1,4700.0):
        raise ValueError(f'Seed reconciliation failed: {seed}')
    with (REFERENCE/'international_booking.csv').open(encoding='utf-8-sig',newline='') as stream:
        expected=list(csv.DictReader(stream))
    from decimal import Decimal
    international=fact.filter("source_system='international_reference'").agg(F.count('*').alias('n'),
        F.sum('fare_amount').alias('fare'),F.sum('cancelled_count').alias('cancelled'),F.sum('collected_amount_egp').alias('collected')).first()
    if (international.n,international.fare,international.cancelled,international.collected)!=(len(expected),
        sum(Decimal(r['fare_amount']) for r in expected),sum(r['booking_status']=='Cancelled' for r in expected),
        sum(Decimal(r['fare_amount']) for r in expected if r['booking_status']=='Confirmed')):
        raise ValueError('International seed reconciliation failed: '+str(international))


if __name__ == '__main__':
    main()
