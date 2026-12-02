#!/usr/bin/env bash
set -euo pipefail
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT/airflow"
docker compose exec namenode hdfs dfs -mkdir -p /data/flight_bookings
docker compose exec -T namenode hdfs dfs -mkdir -p /user/hive/warehouse
docker compose exec -T namenode hdfs dfs -chown airflow /user/hive/warehouse
for csv in "$PROJECT_ROOT"/data/*.csv; do
  docker compose exec namenode hdfs dfs -put -f "/seed/$(basename "$csv")" /data/flight_bookings/
done
echo 'CSV sample files are now in HDFS: /data/flight_bookings'
