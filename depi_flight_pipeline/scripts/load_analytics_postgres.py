"""Publish the validated CSV snapshot transactionally to a separate demo database."""
import csv
import hashlib
import io
import json
import os
from pathlib import Path

import psycopg2
from psycopg2 import sql

EXPORT = Path('/opt/airflow/exports')
TYPES = {'string':'text','int':'integer','bigint':'bigint','double':'double precision',
         'boolean':'boolean','date':'date','timestamp':'timestamp','decimal(12,2)':'numeric(12,2)',
         'decimal(27,6)':'numeric(27,6)'}
KEYS = {'dim_airport':'airport_key','dim_passenger':'passenger_key','dim_flight':'flight_key',
        'dim_ticket':'ticket_key','dim_payment':'payment_key','dim_weather':'weather_key',
        'dim_date':'date_key','fact_booking':'booking_key'}
RELATIONS = [('passenger_key','dim_passenger','passenger_key'),('flight_key','dim_flight','flight_key'),
             ('ticket_key','dim_ticket','ticket_key'),('payment_key','dim_payment','payment_key'),
             ('origin_airport_key','dim_airport','airport_key'),('destination_airport_key','dim_airport','airport_key'),
             ('travel_date_key','dim_date','date_key'),('weather_key','dim_weather','weather_key')]


def main():
    manifest = json.loads((EXPORT/'manifest.json').read_text(encoding='utf-8'))
    for name, info in manifest['tables'].items():
        if name not in KEYS:
            raise ValueError(f'Unexpected export table {name}')
        if hashlib.sha256((EXPORT/f'{name}.csv').read_bytes()).hexdigest()!=info['sha256']:
            raise ValueError(f'Snapshot changed or was corrupted: {name}')
    if set(manifest['tables'])!=set(KEYS):
        raise ValueError('Incomplete snapshot')
    admin_dsn = os.environ.get('FLIGHT_POSTGRES_ADMIN_DSN','dbname=airflow user=airflow password=airflow host=postgres')
    admin=psycopg2.connect(admin_dsn)
    try:
        admin.autocommit=True
        with admin.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname='flight_analytics'")
            if not cur.fetchone(): cur.execute('CREATE DATABASE flight_analytics')
    finally:
        admin.close()
    parameters=psycopg2.extensions.parse_dsn(admin_dsn);parameters['dbname']='flight_analytics'
    with psycopg2.connect(**parameters) as conn:
        with conn.cursor() as cur:
            cur.execute('CREATE SCHEMA IF NOT EXISTS analytics')
            for name in ['fact_booking']+[n for n in KEYS if n!='fact_booking']:
                cur.execute(sql.SQL('DROP TABLE IF EXISTS analytics.{} CASCADE').format(sql.Identifier(name)))
            for name, info in manifest['tables'].items():
                columns = [sql.SQL('{} {}').format(sql.Identifier(c['name']),sql.SQL(TYPES[c['spark_type']])) for c in info['columns']]
                columns.append(sql.SQL('PRIMARY KEY ({})').format(sql.Identifier(KEYS[name])))
                cur.execute(sql.SQL('CREATE TABLE analytics.{} ({})').format(sql.Identifier(name),sql.SQL(',').join(columns)))
                with (EXPORT/f'{name}.csv').open(encoding='utf-8-sig',newline='') as stream:
                    cur.copy_expert(sql.SQL('COPY analytics.{} FROM STDIN WITH (FORMAT CSV, HEADER TRUE, NULL \'\')').format(sql.Identifier(name)),stream)
                cur.execute(sql.SQL('SELECT count(*) FROM analytics.{}').format(sql.Identifier(name)))
                if cur.fetchone()[0]!=info['rows']: raise ValueError(f'Postgres count mismatch {name}')
            for foreign, dim, primary in RELATIONS:
                cur.execute(sql.SQL('ALTER TABLE analytics.fact_booking ADD FOREIGN KEY ({}) REFERENCES analytics.{} ({})').format(
                    sql.Identifier(foreign),sql.Identifier(dim),sql.Identifier(primary)))
            cur.execute('''CREATE OR REPLACE VIEW analytics.booking_overview AS
                SELECT source_system,count(*) bookings,sum(cancelled_count) cancelled,
                  sum(collected_amount_egp) collected_egp,
                  sum(CASE WHEN weather_available THEN 1 ELSE 0 END) weather_matched,
                  sum(CASE WHEN details_complete THEN 1 ELSE 0 END) details_complete
                FROM analytics.fact_booking GROUP BY source_system''')
            cur.execute('''CREATE TABLE IF NOT EXISTS analytics.refresh_audit (
                snapshot_id text PRIMARY KEY, loaded_at timestamptz DEFAULT now(), manifest jsonb NOT NULL)''')
            cur.execute('INSERT INTO analytics.refresh_audit(snapshot_id,manifest) VALUES (%s,%s) ON CONFLICT (snapshot_id) DO NOTHING',
                        (manifest['snapshot_id'],json.dumps(manifest)))
            cur.execute('SELECT count(*),sum(cancelled_count),sum(collected_amount_egp) FROM analytics.fact_booking')
            result=cur.fetchone()
            expected=manifest['summary']
            if (result[0],result[1],float(result[2]))!=(expected['bookings'],expected['cancelled'],expected['collected_egp']):
                raise ValueError(f'Warehouse reconciliation failed {result}')
            print(f'VERIFIED Postgres flight_analytics.analytics: {result}; snapshot={manifest["snapshot_id"]}',flush=True)


if __name__=='__main__': main()
