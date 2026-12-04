param(
    [ValidateSet('full','incremental')][string]$Mode = 'full',
    [ValidateRange(0,2147483647)][int]$WaitSeconds = 3600,
    [string]$StorePath = ''
)
$ErrorActionPreference = 'Stop'
$repositoryRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$pythonPath = Join-Path $repositoryRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Create the repository Python 3.12 .venv first.' }
$backupArguments = @((Join-Path $PSScriptRoot 'backup_flight_data.py'))
if ($StorePath) { $backupArguments += @('--store', $StorePath) }
$backupArguments += @('backup','--mode',$Mode,'--wait-seconds',"$WaitSeconds")
& $pythonPath @backupArguments
if ($LASTEXITCODE -ne 0) { throw 'Backup failed. Inspect the error above; no new LATEST checkpoint was published.' }
