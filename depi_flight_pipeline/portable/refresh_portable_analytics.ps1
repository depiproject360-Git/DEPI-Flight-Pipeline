param([int]$TimeoutSeconds = 3600)
$ErrorActionPreference = 'Stop'
$project = Join-Path $PSScriptRoot 'project'
$compose = Join-Path $project 'airflow/compose.portable.runtime.json'
if (-not (Test-Path -LiteralPath $compose)) { throw 'Run START_PROJECT.cmd first.' }
$command = Get-Command docker -ErrorAction SilentlyContinue
$docker = if ($command) { $command.Source } else { @((Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin/docker.exe'), (Join-Path $env:ProgramFiles 'Docker/Docker/resources/bin/docker.exe')) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1 }
function Invoke-PortableDocker([string[]]$Arguments) {
    & $docker compose -f $compose --project-directory (Join-Path $project 'airflow') @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Docker failed: $($Arguments -join ' ')" }
}
$runId = 'portable_' + [guid]::NewGuid().ToString('N')
Invoke-PortableDocker @('exec','-T','airflow-scheduler','airflow','dags','unpause','hdfs_to_hive_batch_pipeline')
Invoke-PortableDocker @('exec','-T','airflow-scheduler','airflow','dags','trigger','hdfs_to_hive_batch_pipeline','--run-id',$runId)
$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
while ((Get-Date) -lt $deadline) {
    $query = "SELECT state FROM dag_run WHERE dag_id='hdfs_to_hive_batch_pipeline' AND run_id='$runId';"
    $state = (Invoke-PortableDocker @('exec','-T','postgres','psql','-U','airflow','-d','airflow','-qAt','-c',$query) | Out-String).Trim()
    if ($state -eq 'failed') { throw "Analytics failed: $runId. Inspect Airflow task logs." }
    if ($state -eq 'success') {
        $manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $project 'outputs/analytics/manifest.json') | ConvertFrom-Json
        $manifest.summary | Format-List
        Write-Host "PASS portable analytics: $runId ; snapshot=$($manifest.snapshot_id)"
        Write-Host 'Open OPEN_POWER_BI.cmd and click Refresh to import this snapshot.'
        return
    }
    Start-Sleep -Seconds 5
}
throw "Stopped waiting after $TimeoutSeconds seconds for $runId. This does not cancel the Airflow run. Check its state and task logs before starting another run; accumulated streaming history may need a longer -TimeoutSeconds."
