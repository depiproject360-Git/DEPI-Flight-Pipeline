param([switch]$StartServices)
$ErrorActionPreference = 'Stop'
$url = 'http://localhost:8090'
try {
    $null = Invoke-WebRequest -Uri "$url/api/health" -UseBasicParsing -TimeoutSec 5
}
catch {
    if (-not $StartServices) {
        throw 'Booking portal is not ready. Run this script with -StartServices to start the existing local stack.'
    }
    & (Join-Path $PSScriptRoot 'start_flight_pipeline.ps1') -SkipBuild -ReplayWeather
    $null = Invoke-WebRequest -Uri "$url/api/health" -UseBasicParsing -TimeoutSec 10
}
Start-Process $url
Write-Host "Opened local booking interface: $url"
