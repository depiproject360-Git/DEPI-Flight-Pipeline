[CmdletBinding(SupportsShouldProcess)]
param([ValidateRange(5,1440)][int]$IntervalMinutes = 5)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$python = Join-Path $root '.venv/Scripts/python.exe'
$runner = Join-Path $PSScriptRoot 'publish_github.py'
$config = Join-Path $root 'depi_flight_pipeline/outputs/public_github_sync.json'
foreach ($path in @($python,$runner,$config)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing $path" }
}
$sha = [Security.Cryptography.SHA256]::Create()
try { $suffix = ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($root.ToLowerInvariant())))).Replace('-','').Substring(0,10) }
finally { $sha.Dispose() }
$name = "DEPI_Flight_Public_Sync_$suffix"
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$action = New-ScheduledTaskAction -Execute (Get-Command powershell.exe).Source -Argument ('-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}"' -f (Join-Path $PSScriptRoot 'run_public_sync.ps1')) -WorkingDirectory $root
$triggers = @(
    (New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes($IntervalMinutes) -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes)),
    (New-ScheduledTaskTrigger -AtLogOn -User $user)
)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 10)
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
if ($PSCmdlet.ShouldProcess($name, 'Register public flight source synchronization')) {
    Register-ScheduledTask -TaskName $name -Action $action -Trigger $triggers -Settings $settings -Principal $principal -Description 'Publish saved flight source files to the configured public GitHub repository; excludes ignored runtime data and credentials.' -Force | Out-Null
    Write-Output "Installed $name every $IntervalMinutes minutes and at sign-in."
}
