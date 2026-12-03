"""Read the replayed Parquet files and reconcile retained Kafka offsets."""
import json
from pathlib import Path
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

root = Path('/opt/airflow/exports')
audit_path = root / 'stream_recovery_20261202.json'
audit = json.loads(audit_path.read_text())
paths = json.loads((root / 'recovery_paths_20261203.json').read_text())
spark = SparkSession.builder.appName('Verify retained Kafka replay').getOrCreate()
spark.sparkContext.setLogLevel('WARN')
try:
    start = audit['replay_start_offset']
    end = audit['kafka_bounds']['end']
    rows = spark.read.parquet(*paths).filter(
        (F.col('kafka_partition') == 0) &
        (F.col('kafka_offset') >= start) & (F.col('kafka_offset') < end))
    offsets = [r.kafka_offset for r in rows.select('kafka_offset').collect()]
    assert sorted(offsets) == list(range(start, end)), 'Missing or duplicate Kafka offsets'
    assert rows.filter(~F.col('is_valid')).count() == 0, 'Invalid replayed events'
    audit.update(status='PASS', recovered_offsets=len(offsets),
                 minimum_offset=min(offsets), maximum_offset=max(offsets),
                 verification='Exact offset set read back from replayed Parquet')
    audit_path.write_text(json.dumps(audit, indent=2) + '\n')
    print(json.dumps(audit))
finally:
    spark.stop()
