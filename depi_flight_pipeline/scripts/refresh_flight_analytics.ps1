param(
    [int]$TimeoutSeconds = 3600,
    [ValidateSet('full','incremental')][string]$Mode = 'full'
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$dockerCommand = Get-Command docker -ErrorAction SilentlyContinue
$dockerPath = if ($dockerCommand) { $dockerCommand.Source } else { Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin/docker.exe' }
if (-not (Test-Path -LiteralPath $dockerPath)) { throw 'Start Docker Desktop first.' }
function Invoke-FlightDocker {
    param([string[]]$DockerArgs)
    & $dockerPath @DockerArgs
    if ($LASTEXITCODE -ne 0) { throw "Docker failed: $($DockerArgs -join ' ')" }
}
$runId = 'analytics_' + [guid]::NewGuid().ToString('N')
Push-Location (Join-Path $projectRoot 'airflow')
try {
    Invoke-FlightDocker -DockerArgs @('compose','exec','-T','airflow-scheduler','airflow','dags','unpause','hdfs_to_hive_batch_pipeline')
    $runConfig = '{"load_mode":"' + $Mode + '"}'
    # Windows PowerShell 5.1 strips unescaped JSON quotes in native arguments.
    if ($PSVersionTable.PSVersion.Major -le 5 -or $PSNativeCommandArgumentPassing -eq 'Legacy') {
        $runConfig = $runConfig.Replace('"', '\"')
    }
    Invoke-FlightDocker -DockerArgs @('compose','exec','-T','airflow-scheduler','airflow','dags','trigger','hdfs_to_hive_batch_pipeline','--run-id',$runId,'--conf',$runConfig)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        $query = "SELECT state FROM dag_run WHERE dag_id='hdfs_to_hive_batch_pipeline' AND run_id='$runId';"
        $state = (Invoke-FlightDocker -DockerArgs @('compose','exec','-T','postgres','psql','-U','airflow','-d','airflow','-qAt','-c',$query) | Out-String).Trim()
        if ($state -eq 'failed') { throw "Analytics DAG failed: $runId. Inspect task logs in Airflow." }
        if ($state -eq 'success') {
            $manifest = Get-Content -Raw (Join-Path $projectRoot 'outputs/analytics/manifest.json') | ConvertFrom-Json
            $manifest.summary | Format-List
            Write-Host "PASS: analytics refreshed. mode=$($manifest.mode) run_id=$runId snapshot=$($manifest.snapshot_id) incoming_events=$($manifest.incoming_events)"
            Write-Host 'Open powerbi/FlightAnalytics.pbip and click Refresh. Do not refresh while another mart build is writing the CSV snapshot.'
            return
        }
        Start-Sleep -Seconds 5
    }
    throw "Stopped waiting after $TimeoutSeconds seconds for $runId. This does not cancel or fail the Airflow run. Inspect its current state/logs before triggering another run; allow a longer -TimeoutSeconds for accumulated streaming history."
}
finally { Pop-Location }
