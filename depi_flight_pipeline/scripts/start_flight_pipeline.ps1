param([switch]$SkipBuild, [switch]$ReplayWeather)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$env:WEATHER_REPLAY_PROVENANCE = ''
if ($ReplayWeather) {
    $python = Join-Path (Split-Path -Parent $projectRoot) '.venv/Scripts/python.exe'
    & $python (Join-Path $PSScriptRoot 'fetch_airport_weather.py') --data-dir (Join-Path $projectRoot 'data') --output-dir (Join-Path $projectRoot 'outputs/weather_input')
    if ($LASTEXITCODE -ne 0) { throw 'Host weather acquisition failed; no replay will be configured.' }
    $env:WEATHER_REPLAY_PROVENANCE = '/opt/airflow/weather_input/weather_provenance.json'
    Write-Host 'Explicit weather replay: Docker will validate real responses fetched by Windows, preserving acquisition time.'
}
$talendJar = Join-Path $projectRoot 'outputs/talend_build/flight_reference_etl/flight_reference_etl_0_1.jar'
if (-not (Test-Path -LiteralPath $talendJar)) {
    $talendArchive = Join-Path $projectRoot 'outputs/flight_reference_etl_0.1.zip'
    if (-not (Test-Path -LiteralPath $talendArchive)) {
        throw 'Build flight_reference_etl as a Standalone Job in Studio to outputs/flight_reference_etl_0.1.zip. See talend/README.md.'
    }
    Expand-Archive -LiteralPath $talendArchive -DestinationPath (Join-Path $projectRoot 'outputs/talend_build') -Force
    if (-not (Test-Path -LiteralPath $talendJar)) { throw 'The Studio export does not contain the expected job jar.' }
}
$docker = Get-Command docker -ErrorAction SilentlyContinue
if (-not $docker) {
    $dockerPath = Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin/docker.exe'
    if (-not (Test-Path -LiteralPath $dockerPath)) {
        throw 'Docker Desktop was not found. Install Docker Desktop and start its Linux engine.'
    }
    $env:PATH = "$(Split-Path -Parent $dockerPath);$env:PATH"
}
Push-Location (Join-Path $projectRoot 'airflow')
try {
    docker info --format '{{.ServerVersion}}'
    if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop and wait for the Linux engine to be ready.' }
    docker compose config --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Docker Compose configuration is invalid.' }
    if (-not $SkipBuild) {
        docker compose build
        if ($LASTEXITCODE -ne 0) { throw 'The Airflow image build failed.' }
    }
    docker compose up -d --no-build --wait --wait-timeout 600
    if ($LASTEXITCODE -ne 0) { throw 'One or more services did not start. Check docker compose logs.' }
    $hdfsReady = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        $report = docker compose exec -T namenode hdfs dfsadmin -report 2>&1 | Out-String
        if ($LASTEXITCODE -eq 0 -and $report -match 'Live datanodes \([1-9]') {
            $hdfsReady = $true
            break
        }
        Start-Sleep -Seconds 5
    }
    if (-not $hdfsReady) { throw 'HDFS has no live DataNode yet. Check the datanode logs.' }
    & (Join-Path $PSScriptRoot 'load_data_to_hdfs.ps1')
    docker compose ps
    Write-Host 'Services and CSV upload are ready. Open http://localhost:8080 and trigger hdfs_to_hive_batch_pipeline.'
    Write-Host 'End-user booking portal: http://localhost:8090 (synthetic local bookings; no real payments).'
    Write-Host 'A successful DAG and a readback of Hive tables are still required to validate the pipeline.'
}
finally {
    Pop-Location
}
