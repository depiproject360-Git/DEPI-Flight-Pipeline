param(
    [int]$TimeoutSeconds = 1800,
    [string]$ResumeRunId
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$dockerCommand = Get-Command docker -ErrorAction SilentlyContinue
if ($dockerCommand) {
    $dockerPath = $dockerCommand.Source
}
else {
    $dockerPath = Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin/docker.exe'
    if (-not (Test-Path -LiteralPath $dockerPath)) { throw 'Docker Desktop was not found.' }
}

function Invoke-CheckedDocker {
    param([string[]]$DockerArgs)
    & $dockerPath @DockerArgs
    if ($LASTEXITCODE -ne 0) { throw "Docker failed: $($DockerArgs -join ' ')" }
}

if ($ResumeRunId -and $ResumeRunId -notmatch '^stream_check_[a-f0-9]{32}$') {
    throw 'ResumeRunId must be a stream_check_ identifier printed by an earlier invocation.'
}
$runId = if ($ResumeRunId) { $ResumeRunId } else { 'stream_check_' + [guid]::NewGuid().ToString('N') }
$sparkArgs = @(
    'compose', 'exec', '-T', 'airflow-scheduler', 'spark-submit',
    '--master', 'spark://spark-master:7077',
    '--conf', 'spark.driver.host=airflow-scheduler',
    '--conf', 'spark.driver.bindAddress=0.0.0.0',
    '--conf', 'spark.cores.max=1',
    '--conf', 'spark.hadoop.fs.defaultFS=hdfs://namenode:9000',
    '--conf', 'spark.hadoop.hive.metastore.uris=thrift://hive-metastore:9083',
    '--conf', 'spark.sql.hive.metastore.version=3.1.3',
    '--conf', 'spark.sql.hive.metastore.jars=path',
    '--conf', 'spark.sql.hive.metastore.jars.path=file:///opt/hive-client/*.jar',
    '/opt/airflow/spark_apps/validate_booking_stream.py', '--run-id', $runId
)

function Send-TestBookings {
    param([int]$Count)
    Invoke-CheckedDocker -DockerArgs @(
        'compose', 'run', '--rm', '--no-deps',
        '-e', "PRODUCER_COUNT=$Count", '-e', 'PRODUCER_INTERVAL_SECONDS=0',
        '-e', "PRODUCER_RUN_ID=$runId", 'booking-producer'
    )
}

Push-Location (Join-Path $projectRoot 'airflow')
try {
    if (-not $ResumeRunId) {
        Write-Host "Sending ten acknowledged events: $runId"
        Send-TestBookings -Count 10
        Invoke-CheckedDocker -DockerArgs @(
            'compose', 'exec', '-T', 'airflow-scheduler', 'airflow', 'dags', 'trigger',
            'hdfs_to_hive_batch_pipeline', '--run-id', $runId
        )
    }
    else { Write-Host "Resuming pre-recovery validation for existing DAG run: $runId" }
    $complete = $false
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        $query = "SELECT state FROM dag_run WHERE dag_id='hdfs_to_hive_batch_pipeline' AND run_id='$runId';"
        $state = (Invoke-CheckedDocker -DockerArgs @(
            'compose', 'exec', '-T', 'postgres', 'psql', '-U', 'airflow', '-d', 'airflow', '-qAt', '-c', $query
        ) | Out-String).Trim()
        if ($state -eq 'failed') { throw 'The integration DAG failed. Check its task logs.' }
        if ($state -eq 'success') { $complete = $true; break }
        Start-Sleep -Seconds 5
    }
    if (-not $complete) { throw 'Timed out waiting for the integration DAG.' }
    Invoke-CheckedDocker -DockerArgs ($sparkArgs + @('--expected', '10'))
    try {
        Write-Host 'Stopping the consumer, buffering five events in Kafka, then resuming from checkpoint.'
        Invoke-CheckedDocker -DockerArgs @('compose', 'stop', 'flight-streaming')
        Send-TestBookings -Count 5
    }
    finally {
        Invoke-CheckedDocker -DockerArgs @(
            'compose', 'up', '-d', '--no-build', '--no-deps', '--wait', '--wait-timeout', '180', 'flight-streaming'
        )
    }
    Invoke-CheckedDocker -DockerArgs ($sparkArgs + @('--expected', '15'))
    Write-Host "PASS: 15 valid events reached Hive without duplicate IDs or offsets. run_id=$runId"
}
finally {
    Pop-Location
}
