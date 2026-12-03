#!/usr/bin/env bash
# Run the actual Studio-exported job with container paths, not Windows contexts.
set -euo pipefail
cd /opt/airflow/talend_build/flight_reference_etl
test -f flight_reference_etl_0_1.jar
test -f ../lib/routines.jar
echo 'Running Talend Studio-exported flight_reference_etl 0.1'
java -Xms128M -Xmx512M -cp './*:../lib/*' \
  depi_flight.flight_reference_etl_0_1.flight_reference_etl \
  --context=Default \
  --context_param reference_dir=/opt/airflow/reference \
  --context_param output_dir=/opt/airflow/exports
if [ -f /opt/airflow/reference/international_booking.csv ]; then
  python /opt/airflow/scripts/run_international_reference.py
fi
