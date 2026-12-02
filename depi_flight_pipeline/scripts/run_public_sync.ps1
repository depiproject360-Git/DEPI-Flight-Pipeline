$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$log = Join-Path $root 'depi_flight_pipeline/outputs/public_github_sync.log'
& (Join-Path $root '.venv/Scripts/python.exe') (Join-Path $PSScriptRoot 'publish_github.py') *> $log
exit $LASTEXITCODE
