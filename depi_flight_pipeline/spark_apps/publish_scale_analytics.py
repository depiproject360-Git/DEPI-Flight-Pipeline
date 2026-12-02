"""Publish reconciled, bounded HDFS Gold aggregates for the Power BI scale page."""
import argparse
import csv
import io
import json
import os
from decimal import Decimal
from pathlib import Path
import re


def validate_gold(rows, evidence):
    if not rows or len(rows) > 10000 or len(rows) != evidence['gold_groups']:
        raise ValueError('Gold aggregate size mismatch or serving limit exceeded')
    if (sum(r.bookings for r in rows) != evidence['rows']
            or sum(r.total_fares for r in rows) != Decimal(str(evidence['expected_total_fares']))
            or sum(r.bookings for r in rows if r.booking_status == 'Cancelled') != evidence['actual']['cancelled']):
        raise ValueError('Gold serving reconciliation failed')


def publish(spark, run_id):
    if not re.fullmatch(r'[a-z][a-z0-9_]{0,47}', run_id):
        raise ValueError('Invalid run ID')
    root = Path('/opt/airflow/exports')
    evidence = json.loads((root / 'scale_runs' / run_id / 'validation.json').read_text())
    if evidence['status'] != 'PASS' or evidence['run_id'] != run_id:
        raise ValueError('Run must have matching PASS evidence')
    gold = spark.read.parquet(evidence['hdfs_path'] + '/gold')
    rows = gold.orderBy('travel_date', 'flight_id', 'booking_status').limit(10001).collect()
    validate_gold(rows, evidence)
    buffer = io.StringIO(newline='')
    writer = csv.writer(buffer, lineterminator='\n')
    writer.writerow(['run_id', 'travel_date', 'flight_id', 'booking_status', 'bookings', 'total_fares'])
    for row in rows:
        writer.writerow([run_id, row.travel_date, row.flight_id, row.booking_status, row.bookings, row.total_fares])
    # A single atomic file contains the complete snapshot and its run identity.
    folder = root / 'scale_powerbi'
    folder.mkdir(exist_ok=True)
    temporary = folder / (run_id + '.tmp')
    temporary.write_text(buffer.getvalue(), encoding='utf-8')
    os.replace(temporary, folder / 'scale_gold.csv')
    print(json.dumps({'status': 'PASS', 'run_id': run_id, 'groups': len(rows),
                      'bookings': evidence['rows'], 'powerbi_file': str(folder / 'scale_gold.csv')}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    from pyspark.sql import SparkSession
    session = SparkSession.builder.appName('Publish Flight Scale Gold').getOrCreate()
    try:
        publish(session, args.run_id)
    finally:
        session.stop()
