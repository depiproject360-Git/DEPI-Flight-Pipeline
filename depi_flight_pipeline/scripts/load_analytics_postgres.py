"""Transactional full/incremental publication and authoritative checkpoint export."""
import argparse
import hashlib
import json
import os
from pathlib import Path

import psycopg2
from psycopg2 import sql

EXPORT = Path('/opt/airflow/exports')
TYPES = {'string': 'text', 'int': 'integer', 'bigint': 'bigint', 'double': 'double precision',
         'boolean': 'boolean', 'date': 'date', 'timestamp': 'timestamp', 'decimal(12,2)': 'numeric(12,2)',
         'decimal(27,6)': 'numeric(27,6)'}
KEYS = {'dim_airport': 'airport_key', 'dim_passenger': 'passenger_key', 'dim_flight': 'flight_key',
        'dim_ticket': 'ticket_key', 'dim_payment': 'payment_key', 'dim_weather': 'weather_key',
        'dim_date': 'date_key', 'fact_booking': 'booking_key'}
RELATIONS = [('passenger_key', 'dim_passenger', 'passenger_key'), ('flight_key', 'dim_flight', 'flight_key'),
             ('ticket_key', 'dim_ticket', 'ticket_key'), ('payment_key', 'dim_payment', 'payment_key'),
             ('origin_airport_key', 'dim_airport', 'airport_key'), ('destination_airport_key', 'dim_airport', 'airport_key'),
             ('travel_date_key', 'dim_date', 'date_key'), ('weather_key', 'dim_weather', 'weather_key')]


def verify_snapshot(manifest, export):
    if set(manifest['tables']) != set(KEYS):
        raise ValueError('Incomplete snapshot')
    if manifest.get('mode') not in ('full', 'incremental'):
        raise ValueError('Snapshot requires full or incremental mode')
    for name, info in manifest['tables'].items():
        if hashlib.sha256((export / f'{name}.csv').read_bytes()).hexdigest() != info['sha256']:
            raise ValueError(f'Snapshot changed or was corrupted: {name}')
        names = [c['name'] for c in info['columns']]
        if KEYS[name] not in names or len(set(names)) != len(names):
            raise ValueError(f'Invalid columns: {name}')
        for column in info['columns']:
            if column['spark_type'] not in TYPES:
                raise ValueError(f'Unsupported type: {column}')


def read_state(cur):
    cur.execute("SELECT to_regclass('analytics.pipeline_checkpoint')")
    if cur.fetchone()[0] is None:
        return {}
    cur.execute('SELECT manifest FROM analytics.pipeline_checkpoint WHERE singleton=1')
    row = cur.fetchone()
    return row[0] if row else {}


def publish(conn, manifest, export):
    """Caller owns transaction; checkpoint and rows commit or roll back together."""
    verify_snapshot(manifest, export)
    with conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(hashtext('flight_analytics_publish'))")
        state = read_state(cur)
        if state.get('snapshot_id') == manifest['snapshot_id']:
            if state != manifest:
                raise ValueError('Snapshot ID reused with different content')
            return 'already_committed'
        if state.get('snapshot_id') != manifest.get('parent_snapshot_id'):
            raise ValueError('Stale snapshot parent; rebuild from the committed checkpoint')
        incremental = manifest['mode'] == 'incremental'
        if incremental:
            if not state:
                raise ValueError('No successful checkpoint. Run full first.')
            for name, info in manifest['tables'].items():
                if info['columns'] != state['tables'][name]['columns']:
                    raise ValueError('Schema changed. Run full first.')
        cur.execute('CREATE SCHEMA IF NOT EXISTS analytics')
        if not incremental:
            for name in ['fact_booking'] + [n for n in KEYS if n != 'fact_booking']:
                cur.execute(sql.SQL('DROP TABLE IF EXISTS analytics.{} CASCADE').format(sql.Identifier(name)))
        changes = {}
        for index, name in enumerate(KEYS):  # Dimensions must precede facts.
            info = manifest['tables'][name]
            columns = [sql.SQL('{} {}').format(sql.Identifier(c['name']), sql.SQL(TYPES[c['spark_type']]))
                       for c in info['columns']]
            columns.append(sql.SQL('PRIMARY KEY ({})').format(sql.Identifier(KEYS[name])))
            if not incremental:
                cur.execute(sql.SQL('CREATE TABLE analytics.{} ({})').format(sql.Identifier(name), sql.SQL(',').join(columns)))
            stage = sql.Identifier(f'load_stage_{index}')
            cur.execute(sql.SQL('CREATE TEMP TABLE {} ({}) ON COMMIT DROP').format(stage, sql.SQL(',').join(columns)))
            with (export / f'{name}.csv').open(encoding='utf-8-sig', newline='') as stream:
                cur.copy_expert(sql.SQL("COPY {} FROM STDIN WITH (FORMAT CSV, HEADER TRUE, NULL '')").format(stage), stream)
            cur.execute(sql.SQL('SELECT count(*) FROM {}').format(stage))
            if cur.fetchone()[0] != info['rows']:
                raise ValueError(f'Stage count mismatch: {name}')
            identifiers = [sql.Identifier(c['name']) for c in info['columns']]
            nonkeys = [c for c in identifiers if c != sql.Identifier(KEYS[name])]
            # Compare typed records so unchanged rows are never rewritten.
            updates = sql.SQL(',').join(sql.SQL('{}=EXCLUDED.{}').format(c, c) for c in nonkeys)
            different = sql.SQL(' OR ').join(sql.SQL('target.{} IS DISTINCT FROM EXCLUDED.{}').format(c, c) for c in nonkeys)
            cur.execute(sql.SQL('INSERT INTO analytics.{} AS target ({}) SELECT {} FROM {} WHERE TRUE '
                                'ON CONFLICT ({}) DO UPDATE SET {} WHERE {}').format(
                sql.Identifier(name), sql.SQL(',').join(identifiers), sql.SQL(',').join(identifiers), stage,
                sql.Identifier(KEYS[name]), updates, different))
            changes[name] = cur.rowcount
            if name == 'fact_booking':
                cur.execute(sql.SQL('SELECT count(*) FROM analytics.fact_booking t WHERE NOT EXISTS '
                                    '(SELECT 1 FROM {} s WHERE s.booking_key=t.booking_key)').format(stage))
                if cur.fetchone()[0]:
                    raise ValueError('Snapshot removed bookings. Use full for hard deletes; cancellations use upserts.')
        if not incremental:
            for foreign, dim, primary in RELATIONS:
                cur.execute(sql.SQL('ALTER TABLE analytics.fact_booking ADD FOREIGN KEY ({}) REFERENCES analytics.{} ({})').format(
                    sql.Identifier(foreign), sql.Identifier(dim), sql.Identifier(primary)))
        cur.execute('''CREATE OR REPLACE VIEW analytics.booking_overview AS
            SELECT source_system,count(*) bookings,sum(cancelled_count) cancelled,
              sum(collected_amount_egp) collected_egp,
              sum(CASE WHEN weather_available THEN 1 ELSE 0 END) weather_matched,
              sum(CASE WHEN details_complete THEN 1 ELSE 0 END) details_complete
            FROM analytics.fact_booking GROUP BY source_system''')
        cur.execute('SELECT count(*),sum(cancelled_count),sum(collected_amount_egp) FROM analytics.fact_booking')
        result = cur.fetchone()
        expected = manifest['summary']
        from decimal import Decimal
        if (result[0], result[1], result[2]) != (expected['bookings'], expected['cancelled'], Decimal(str(expected['collected_egp']))):
            raise ValueError(f'Warehouse reconciliation failed: {result}')
        cur.execute('''CREATE TABLE IF NOT EXISTS analytics.refresh_audit (
            snapshot_id text PRIMARY KEY, loaded_at timestamptz DEFAULT now(), manifest jsonb NOT NULL)''')
        cur.execute('INSERT INTO analytics.refresh_audit(snapshot_id,manifest) VALUES (%s,%s)',
                    (manifest['snapshot_id'], json.dumps(manifest)))
        cur.execute('''CREATE TABLE IF NOT EXISTS analytics.pipeline_checkpoint (
            singleton integer PRIMARY KEY CHECK (singleton=1), manifest jsonb NOT NULL,
            committed_at timestamptz NOT NULL DEFAULT now())''')
        cur.execute('''INSERT INTO analytics.pipeline_checkpoint(singleton,manifest) VALUES (1,%s)
            ON CONFLICT (singleton) DO UPDATE SET manifest=EXCLUDED.manifest, committed_at=now()''', (json.dumps(manifest),))
        return changes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--export-state', action='store_true')
    args = parser.parse_args()
    admin_dsn = os.environ.get('FLIGHT_POSTGRES_ADMIN_DSN', 'dbname=airflow user=airflow password=airflow host=postgres')
    admin = psycopg2.connect(admin_dsn)
    try:
        admin.autocommit = True
        with admin.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname='flight_analytics'")
            if not cur.fetchone():
                cur.execute('CREATE DATABASE flight_analytics')
    finally:
        admin.close()
    parameters = psycopg2.extensions.parse_dsn(admin_dsn)
    parameters['dbname'] = 'flight_analytics'
    with psycopg2.connect(**parameters) as conn:
        if args.export_state:
            with conn.cursor() as cur:
                state = read_state(cur)
            EXPORT.mkdir(parents=True, exist_ok=True)
            staging = EXPORT/'committed_state.json.tmp'
            staging.write_text(json.dumps(state), encoding='utf-8')
            os.replace(staging, EXPORT/'committed_state.json')
        else:
            manifest = json.loads((EXPORT/'manifest.json').read_text(encoding='utf-8'))
            result = publish(conn, manifest, EXPORT)
    # Report success only after the connection context commits.
    if not args.export_state:
        print(f'VERIFIED Postgres snapshot={manifest["snapshot_id"]}; mode={manifest["mode"]}; changed={result}', flush=True)


if __name__ == '__main__':
    main()
