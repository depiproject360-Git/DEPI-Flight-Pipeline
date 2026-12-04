"""Bounded Spark/HDFS test of actual offset selection and latest-event merging.

Run with spark-submit in the scheduler; no production Hive tables are changed.
"""
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'spark_apps'))
sys.path.insert(0, '/opt/airflow/spark_apps')


def main():
    from pyspark.sql import SparkSession
    from build_booking_mart import EVENT_STATE_ROOT, read_event_batch
    spark = SparkSession.builder.appName('Test Incremental Booking Events').getOrCreate()
    spark.sparkContext.setLogLevel('WARN')
    spark.conf.set('spark.sql.shuffle.partitions', '1')
    root = EVENT_STATE_ROOT+'/test_'+uuid.uuid4().hex
    path = spark._jvm.org.apache.hadoop.fs.Path(root)
    fs = path.getFileSystem(spark._jsc.hadoopConfiguration())
    try:
        def source(rows):
            # SQL VALUES keeps the fixture entirely in the JVM, avoiding Python workers.
            values = ','.join("('%s',%d,%d,%d,'%s','%s',%s)" % row for row in rows)
            return spark.sql('''SELECT 'bookings' kafka_topic, cast(partition AS int) kafka_partition,
                cast(offset AS bigint) kafka_offset, cast(booking AS bigint) booking_id,
                event event_id, cast(event_time AS timestamp) kafka_timestamp, valid is_valid,
                CASE WHEN event='cancel' THEN 'Cancelled' ELSE 'Confirmed' END flight_status
                FROM VALUES '''+values+''' AS t(event,partition,offset,booking,event_time,ignored,valid)''')
        baseline = [('create',0,0,1,'2026-12-04 00:00:00','', 'true'),
                    ('invalid',0,1,9,'2026-12-04 00:00:01','', 'false')]
        full, offsets, count = read_event_batch(spark, source(baseline), {}, 'full')
        assert count == 2
        assert full.count() == 1
        assert offsets == [dict(topic='bookings', partition=0, offset=1)]
        full.write.mode('errorifexists').parquet(root+'/full')
        state = dict(offsets=offsets, event_state_path=root+'/full')
        new = [('cancel',0,2,1,'2026-12-04 00:00:02','', 'true'),
               ('new',0,3,2,'2026-12-04 00:00:03','', 'true'),
               ('partition',1,0,3,'2026-12-04 00:00:04','', 'true')]
        all_events = source(baseline+new)
        merged, next_offsets, count = read_event_batch(spark, all_events, state, 'incremental')
        assert count == 3, count
        actual = {r.booking_id:r.flight_status for r in merged.collect()}
        assert actual == {1:'Cancelled',2:'Confirmed',3:'Confirmed'}, actual
        assert sorted((r['partition'],r['offset']) for r in next_offsets) == [(0,3),(1,0)]
        # A failed publication keeps the previous state; retry must see the same new events.
        retry, retry_offsets, count = read_event_batch(spark, all_events, state, 'incremental')
        assert count == 3 and retry.count() == 3 and retry_offsets == next_offsets
        merged.write.mode('errorifexists').parquet(root+'/incremental')
        committed = dict(offsets=next_offsets,event_state_path=root+'/incremental')
        unchanged, same_offsets, count = read_event_batch(spark, all_events, committed, 'incremental')
        assert count == 0 and unchanged.count() == 3 and same_offsets == next_offsets
        print('PASS Spark/HDFS: full baseline, new offsets, cancellation upsert state, new partition, failed-publication replay, no-new-events retry', flush=True)
    finally:
        # Delete only this test's UUID directory; never the committed state or its parent.
        if not path.toString().startswith(EVENT_STATE_ROOT+'/test_'):
            raise ValueError('Unexpected test cleanup path')
        fs.delete(path, True)
        spark.stop()


if __name__ == '__main__':
    main()
