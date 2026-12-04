"""Real PostgreSQL publication tests; creates and drops only an isolated test DB."""
import copy
import csv
import hashlib
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
import uuid

try:
    import psycopg2
    from psycopg2 import sql
except ImportError:
    psycopg2 = None

SCRIPT = Path(os.environ.get('ANALYTICS_PUBLISHER', Path(__file__).resolve().parents[1]/'scripts/load_analytics_postgres.py'))


@unittest.skipUnless(psycopg2 and os.environ.get('TEST_POSTGRES_DSN'), 'Set TEST_POSTGRES_DSN and install psycopg2 for isolated PostgreSQL tests')
class PublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('publisher', SCRIPT)
        cls.publisher = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.publisher)
        cls.database = 'test_analytics_' + uuid.uuid4().hex
        cls.admin = psycopg2.connect(os.environ['TEST_POSTGRES_DSN'])
        cls.admin.autocommit = True
        with cls.admin.cursor() as cur:
            cur.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(cls.database)))
        cls.parameters = psycopg2.extensions.parse_dsn(os.environ['TEST_POSTGRES_DSN'])
        cls.parameters['dbname'] = cls.database

    @classmethod
    def tearDownClass(cls):
        with cls.admin.cursor() as cur:
            cur.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(cls.database)))
        cls.admin.close()

    def setUp(self):
        self.conn = psycopg2.connect(**self.parameters)
        with self.conn:
            with self.conn.cursor() as cur:
                cur.execute('DROP SCHEMA IF EXISTS analytics CASCADE')
        self.temp = tempfile.TemporaryDirectory()
        self.export = Path(self.temp.name)
        self.rows = {name: [{key: '1', 'label': 'original'}] for name, key in self.publisher.KEYS.items() if name != 'fact_booking'}
        self.rows['fact_booking'] = [dict(booking_key='kafka:1', source_system='kafka', passenger_key='1', flight_key='1', ticket_key='1', payment_key='1', origin_airport_key='1', destination_airport_key='1', travel_date_key='1', weather_key='1', cancelled_count=0, collected_amount_egp='100.00', weather_available=True, details_complete=True)]

    def tearDown(self):
        self.conn.close()
        self.temp.cleanup()

    def snapshot(self, name, mode='full', parent=None):
        manifest = dict(snapshot_id=name, mode=mode, parent_snapshot_id=parent,
                        offsets=[dict(topic='bookings', partition=0, offset=int(name[-1]))],
                        event_state_path='hdfs://test/'+name, tables={})
        for table, rows in self.rows.items():
            path = self.export/f'{table}.csv'
            columns = list(rows[0])
            with path.open('w', newline='', encoding='utf-8-sig') as stream:
                writer = csv.DictWriter(stream, fieldnames=columns)
                writer.writeheader()
                writer.writerows(rows)
            manifest['tables'][table] = dict(rows=len(rows), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                columns=[dict(name=c, spark_type=('int' if c == 'cancelled_count' else 'decimal(12,2)' if c == 'collected_amount_egp' else 'boolean' if c in ('weather_available','details_complete') else 'string')) for c in columns])
        from decimal import Decimal
        manifest['summary'] = dict(bookings=len(self.rows['fact_booking']),
            cancelled=sum(r['cancelled_count'] for r in self.rows['fact_booking']),
            collected_egp=str(sum(Decimal(r['collected_amount_egp']) for r in self.rows['fact_booking'])))
        return manifest

    def publish(self, manifest):
        with self.conn:
            return self.publisher.publish(self.conn, manifest, self.export)

    def checkpoint(self):
        with self.conn:
            with self.conn.cursor() as cur:
                return self.publisher.read_state(cur)

    def test_full_incremental_update_cancel_and_retry(self):
        self.publish(self.snapshot('s1'))
        second = copy.deepcopy(self.rows['fact_booking'][0])
        second['booking_key'] = 'kafka:2'
        self.rows['fact_booking'].append(second)
        self.rows['fact_booking'][0].update(cancelled_count=1, collected_amount_egp='0.00')
        self.rows['dim_passenger'][0]['label'] = 'updated'
        manifest = self.snapshot('s2', 'incremental', 's1')
        changed = self.publish(manifest)
        self.assertEqual(changed['fact_booking'], 2)
        self.assertEqual(changed['dim_passenger'], 1)
        self.assertEqual(changed['dim_flight'], 0)
        self.assertEqual(self.publish(manifest), 'already_committed')
        collision = copy.deepcopy(manifest)
        collision['incoming_events'] = 999
        with self.assertRaisesRegex(ValueError, 'Snapshot ID reused'):
            self.publish(collision)
        self.assertEqual(self.checkpoint()['snapshot_id'], 's2')
        self.assertTrue(all(n == 0 for n in self.publish(self.snapshot('s3', 'incremental', 's2')).values()))
        with self.conn, self.conn.cursor() as cur:
            cur.execute('SELECT count(*),sum(cancelled_count),sum(collected_amount_egp) FROM analytics.fact_booking')
            self.assertEqual(tuple(map(str, cur.fetchone())), ('2','1','100.00'))

    def test_failure_rolls_back_rows_and_checkpoint_then_retry(self):
        self.publish(self.snapshot('s1'))
        self.rows['fact_booking'][0].update(cancelled_count=1, collected_amount_egp='0.00')
        manifest = self.snapshot('s2', 'incremental', 's1')
        manifest['summary']['bookings'] = 999
        with self.assertRaisesRegex(ValueError, 'reconciliation'):
            self.publish(manifest)
        self.assertEqual(self.checkpoint()['snapshot_id'], 's1')
        with self.conn, self.conn.cursor() as cur:
            cur.execute('SELECT cancelled_count FROM analytics.fact_booking')
            self.assertEqual(cur.fetchone()[0], 0)
        manifest['summary']['bookings'] = 1
        self.publish(manifest)
        self.assertEqual(self.checkpoint()['offsets'][0]['offset'], 2)

    def test_stale_schema_corrupt_and_missing_checkpoint(self):
        with self.assertRaisesRegex(ValueError, 'No successful checkpoint'):
            self.publish(self.snapshot('s1', 'incremental'))
        self.publish(self.snapshot('s1'))
        with self.assertRaisesRegex(ValueError, 'Stale snapshot'):
            self.publish(self.snapshot('s2', 'incremental', 'old'))
        self.rows['dim_passenger'][0]['new_column'] = 'new'
        with self.assertRaisesRegex(ValueError, 'Schema changed'):
            self.publish(self.snapshot('s2', 'incremental', 's1'))
        self.rows['dim_passenger'][0].pop('new_column')
        manifest = self.snapshot('s2', 'incremental', 's1')
        (self.export/'fact_booking.csv').write_text('corrupt', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'corrupted'):
            self.publish(manifest)
        self.assertEqual(self.checkpoint()['snapshot_id'], 's1')

    def test_orphan_rolls_back_and_full_replaces(self):
        self.publish(self.snapshot('s1'))
        self.rows['fact_booking'][0]['passenger_key'] = 'missing'
        with self.assertRaises(psycopg2.IntegrityError):
            self.publish(self.snapshot('s2', 'incremental', 's1'))
        self.assertEqual(self.checkpoint()['snapshot_id'], 's1')
        self.rows['fact_booking'][0]['passenger_key'] = '1'
        self.rows['dim_passenger'][0]['label'] = 'rebuilt'
        self.publish(self.snapshot('s2', 'full', 's1'))
        self.assertEqual(self.checkpoint()['snapshot_id'], 's2')

    def test_hard_delete_requires_full_and_preserves_checkpoint(self):
        extra = copy.deepcopy(self.rows['fact_booking'][0])
        extra['booking_key'] = 'kafka:2'
        self.rows['fact_booking'].append(extra)
        self.publish(self.snapshot('s1'))
        self.rows['fact_booking'].pop()
        with self.assertRaisesRegex(ValueError, 'removed bookings'):
            self.publish(self.snapshot('s2', 'incremental', 's1'))
        self.assertEqual(self.checkpoint()['snapshot_id'], 's1')
        self.publish(self.snapshot('s2', 'full', 's1'))
        with self.conn, self.conn.cursor() as cur:
            cur.execute('SELECT count(*) FROM analytics.fact_booking')
            self.assertEqual(cur.fetchone()[0], 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
