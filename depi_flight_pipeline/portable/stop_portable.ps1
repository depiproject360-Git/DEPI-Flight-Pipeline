$ErrorActionPreference = 'Stop'
$compose = Join-Path $PSScriptRoot 'project/airflow/compose.portable.runtime.json'
if (-not (Test-Path -LiteralPath $compose)) { throw 'Start the package first.' }
$docker = Get-Command docker -ErrorAction SilentlyContinue
$exe = if ($docker) { $docker.Source } else { @((Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin/docker.exe'), (Join-Path $env:ProgramFiles 'Docker/Docker/resources/bin/docker.exe')) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1 }
if (-not $exe) { throw 'Docker Desktop was not found.' }
& $exe compose -f $compose stop --timeout 60
if ($LASTEXITCODE -ne 0) { throw 'A service did not stop cleanly.' }
Write-Host 'Stopped. Your volumes and saved data are retained.'
