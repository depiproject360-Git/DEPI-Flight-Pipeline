[CmdletBinding()]
param([switch]$OpenPortal)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$logDirectory = Join-Path $projectRoot 'outputs'
New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null
Start-Transcript -Path (Join-Path $logDirectory 'resume_flight_project.log') -Append | Out-Null
try {
    $docker = Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin/docker.exe'
    if (-not (Test-Path -LiteralPath $docker)) {
        $command = Get-Command docker -ErrorAction SilentlyContinue
        if (-not $command) { throw 'Docker Desktop is not installed at the expected location.' }
        $docker = $command.Source
    }
    function Test-FlightDockerReady {
        $previous = $ErrorActionPreference
        try {
            $ErrorActionPreference = 'Continue'
            & $docker info --format '{{.ServerVersion}}' 2>$null | Out-Null
            return $LASTEXITCODE -eq 0
        } finally { $ErrorActionPreference = $previous }
    }
    if (-not (Test-FlightDockerReady)) {
        $desktop = Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/Docker Desktop.exe'
        if (-not (Test-Path -LiteralPath $desktop)) { throw 'Start Docker Desktop, then run this launcher again.' }
        Start-Process -FilePath $desktop -WindowStyle Hidden
        $deadline = (Get-Date).AddMinutes(10)
        do {
            Start-Sleep -Seconds 5
            if (Test-FlightDockerReady) { break }
        } while ((Get-Date) -lt $deadline)
        if (-not (Test-FlightDockerReady)) { throw 'Docker did not become ready within ten minutes.' }
    }
    $job = Join-Path $projectRoot 'outputs/talend_build/flight_reference_etl/flight_reference_etl_0_1.jar'
    if (-not (Test-Path -LiteralPath $job)) {
        throw 'The saved Talend standalone export is missing. Restore it before resuming.'
    }
    if (-not (Test-Path -LiteralPath (Join-Path $projectRoot 'powerbi/FlightAnalytics.pbip'))) {
        throw 'The saved Power BI project is missing.'
    }
    # Reuse the existing recorded weather input; resuming does not fetch or regenerate it.
    $env:WEATHER_REPLAY_PROVENANCE = if (Test-Path -LiteralPath (Join-Path $projectRoot 'outputs/weather_input/weather_provenance.json')) {
        '/opt/airflow/weather_input/weather_provenance.json'
    } else { '' }
    Push-Location (Join-Path $projectRoot 'airflow')
    try {
        & $docker compose config --quiet
        if ($LASTEXITCODE -ne 0) { throw 'Compose configuration is invalid.' }
        & $docker compose up -d --no-build --pull never --wait --wait-timeout 600
        if ($LASTEXITCODE -ne 0) { throw 'Some services are not ready. See this log and Docker Compose logs.' }
    }
    finally { Pop-Location }
    $health = Invoke-RestMethod -Uri 'http://localhost:8090/api/health' -TimeoutSec 15
    if ($health.database -ne 'ready') { throw 'The saved booking database is not ready.' }
    Write-Host 'Saved project resumed. Booking portal: http://localhost:8090 ; Airflow: http://localhost:8080'
    Write-Host 'Existing volumes, streaming checkpoint, analytics files and Studio export are reused.'
    if ($OpenPortal) { Start-Process 'http://localhost:8090' }
}
finally { Stop-Transcript | Out-Null }
