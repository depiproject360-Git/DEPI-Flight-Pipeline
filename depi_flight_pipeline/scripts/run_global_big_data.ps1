[CmdletBinding()]
param(
    [ValidateRange(1, 1000000000)][long]$Rows = 5000000,
    [ValidateRange(1, 512)][int]$Partitions = 16,
    [ValidatePattern('^[a-z][a-z0-9_]{0,47}$')][string]$RunId = ('global_' + (Get-Date -Format 'yyyyMMdd_HHmmss'))
)
$ErrorActionPreference = 'Stop'
if ($Rows -ge 1000000 -and [IO.DriveInfo]::new('C:\').AvailableFreeSpace -lt 4GB) {
    throw 'Free at least 4 GiB on C: before a large local Docker run; allow additional space for backups and larger volumes.'
}
$projectRoot = Split-Path -Parent $PSScriptRoot
$dockerCommand = Get-Command docker -ErrorAction SilentlyContinue
$docker = if ($dockerCommand) { $dockerCommand.Source } else {
    Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin/docker.exe'
}
if (-not (Test-Path -LiteralPath $docker -PathType Leaf)) { throw 'Docker CLI missing. Start Docker Desktop first.' }
Push-Location (Join-Path $projectRoot 'airflow')
try {
    & $docker compose config --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Invalid Compose configuration.' }
    & $docker compose exec -T airflow-scheduler spark-submit --master spark://spark-master:7077 --conf spark.driver.host=airflow-scheduler --conf spark.driver.bindAddress=0.0.0.0 --conf spark.cores.max=1 --conf spark.executor.memory=512m --conf spark.hadoop.fs.defaultFS=hdfs://namenode:9000 --conf spark.hadoop.hive.metastore.uris=thrift://hive-metastore:9083 --conf spark.sql.hive.metastore.version=3.1.3 --conf spark.sql.hive.metastore.jars=path --conf 'spark.sql.hive.metastore.jars.path=file:///opt/hive-client/*.jar' /opt/airflow/spark_apps/build_global_dataset.py --rows $Rows --partitions $Partitions --run-id $RunId
    if ($LASTEXITCODE -ne 0) { throw "Scale run failed. Inspect logs and use a new RunId after fixing the cause: $RunId" }
    $report = Join-Path $projectRoot "outputs/analytics/global_runs/$RunId/validation.json"
    $result = Get-Content -LiteralPath $report -Raw | ConvertFrom-Json
    if ($result.status -ne 'PASS' -or $result.rows -ne $Rows) { throw 'Scale readback report mismatch.' }
    Write-Host "PASS: $Rows bookings validated. Evidence: $report"
}
finally { Pop-Location }
