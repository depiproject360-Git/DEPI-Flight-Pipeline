#!/usr/bin/env bash
set -euo pipefail
jars=""
for jar in /opt/kafka-jars/*.jar; do
  jars+="${jar},"
done
exec spark-submit \
  --master spark://spark-master:7077 \
  --driver-memory 512m \
  --executor-memory 512m \
  --conf spark.driver.host=flight-streaming \
  --conf spark.driver.bindAddress=0.0.0.0 \
  --conf spark.cores.max=1 \
  --conf spark.executor.cores=1 \
  --conf spark.sql.shuffle.partitions=1 \
  --conf spark.hadoop.fs.defaultFS=hdfs://namenode:9000 \
  --jars "${jars%,}" \
  /opt/airflow/spark_apps/reciever.py
