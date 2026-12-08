#!/usr/bin/env bash
# Execute and monitor a real scheduler-driven cloud DAG, not just a health check.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
mode="${1:-full}"
[[ "$mode" = full || "$mode" = incremental ]] || exit 2
dc() { bash "$ROOT/deployment/azure/compose_demo.sh" "$@"; }
run_id="azure_demo_$(date -u +%Y%m%dT%H%M%SZ)_$RANDOM"
dc exec -T airflow-scheduler airflow dags unpause hdfs_to_hive_batch_pipeline
dc exec -T airflow-scheduler airflow dags trigger hdfs_to_hive_batch_pipeline --run-id "$run_id" --conf "{\"load_mode\":\"$mode\"}"
echo "Monitoring real DAG run: $run_id"
deadline=$((SECONDS + 3600))
iteration=0
while [ "$SECONDS" -lt "$deadline" ]; do
    state="$(dc exec -T postgres psql -U airflow -d airflow -qAt -c "SELECT state FROM dag_run WHERE dag_id='hdfs_to_hive_batch_pipeline' AND run_id='$run_id';")"
    if [ "$((iteration % 6))" -eq 0 ] || [ "$state" = failed ] || [ "$state" = success ]; then
        echo "DAG state: $state"
        dc exec -T postgres psql -U airflow -d airflow -qAt -c "SELECT task_id || ':' || COALESCE(state,'pending') FROM task_instance WHERE dag_id='hdfs_to_hive_batch_pipeline' AND run_id='$run_id' ORDER BY task_id;"
    fi
    if [ "$state" = success ]; then
        dc exec -T airflow-scheduler airflow dags pause hdfs_to_hive_batch_pipeline
        printf '%s\n' "$run_id" > "$ROOT/outputs/azure_last_successful_dag.txt"
        if [[ -f "$ROOT/outputs/analytics/scale_powerbi/scale_gold.csv" && -f "$ROOT/outputs/analytics/global_powerbi/global_gold.csv" ]]; then
            python3 "$ROOT/deployment/azure/stage_powerbi_exports.py"
        fi
        echo "PASS: scheduler-driven cloud analytics run $run_id mode=$mode"
        exit 0
    fi
    if [ "$state" = failed ]; then
        echo 'Cloud DAG failed; inspect Airflow task logs before retrying.' >&2
        exit 1
    fi
    iteration=$((iteration + 1))
    sleep 10
done
echo "Timed out waiting for $run_id; this did not cancel the DAG." >&2
exit 1
