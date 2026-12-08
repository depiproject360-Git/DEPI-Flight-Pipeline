#!/usr/bin/env bash
# Run on a fresh dedicated Ubuntu VM; never against the local saved stack.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
test -f deployment/azure/azure.env || { echo 'Run configure_demo.py first.' >&2; exit 1; }
test -f outputs/talend_build/flight_reference_etl/flight_reference_etl_0_1.jar
test -f outputs/talend_build/lib/routines.jar
mkdir -p airflow/logs airflow/plugins outputs/analytics outputs/weather_input
# Official Airflow container uses uid 50000 and group 0.
sudo chown -R 50000:0 airflow/logs outputs/analytics
sudo chmod -R g+rwX airflow/logs outputs/analytics
dc() {
    bash "$ROOT/deployment/azure/compose_demo.sh" "$@"
}
dc config --quiet
dc build
dc up -d --no-build --wait --wait-timeout 900
dc exec -T namenode hdfs dfs -mkdir -p /data/flight_bookings /user/hive/warehouse
dc exec -T namenode hdfs dfs -chown airflow /user/hive/warehouse
for csv in "$ROOT"/data/*.csv; do
    dc exec -T namenode hdfs dfs -put -f "/seed/$(basename "$csv")" /data/flight_bookings/
done
dc ps
echo 'Services started and samples uploaded. Pipeline execution is still unverified.'
echo 'Trigger hdfs_to_hive_batch_pipeline through an SSH tunnel to Airflow.'
