param([ValidateRange(1024,65535)][int]$LocalPort = 15432)
$ErrorActionPreference = 'Stop'
$repositoryRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
$connectionFile = Join-Path $repositoryRoot 'depi_flight_pipeline/outputs/azure_demo_connection.json'
$connection = Get-Content -LiteralPath $connectionFile -Raw | ConvertFrom-Json
$keyFile = Join-Path $repositoryRoot '.local-validation/azure_access/gateway_rsa'
if (-not (Test-Path -LiteralPath $keyFile)) {
    throw 'Prepare a user-owned, account-restricted gateway_rsa key before starting the tunnel.'
}
$knownHosts = (Resolve-Path -LiteralPath (Join-Path $repositoryRoot $connection.known_hosts)).Path
$sshExecutable = (Get-Command ssh.exe -ErrorAction Stop).Source
$sshArguments = @('-N', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
    '-o', "UserKnownHostsFile=$knownHosts", '-o', 'ExitOnForwardFailure=yes',
    '-o', 'ConnectTimeout=10', '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=3',
    '-i', $keyFile, '-L', "127.0.0.1:${LocalPort}:127.0.0.1:5432",
    "$($connection.operator)@$($connection.host)")
# The scheduled task owns one supervisor. SSH stays in the foreground so stopping
# the task can terminate its process tree. No credentials are printed or copied.
while ($true) {
    & $sshExecutable @sshArguments
    Start-Sleep -Seconds 15
}
