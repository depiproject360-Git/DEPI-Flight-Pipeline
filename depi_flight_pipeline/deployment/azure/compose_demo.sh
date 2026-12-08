#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
exec docker compose --project-name rahhal-azure-demo --project-directory "$ROOT/airflow" \
    --env-file "$ROOT/deployment/azure/azure.env" \
    -f "$ROOT/airflow/docker-compose.yml" \
    -f "$ROOT/deployment/azure/compose.azure.yml" "$@"
