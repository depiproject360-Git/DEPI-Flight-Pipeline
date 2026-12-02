[CmdletBinding()]
param(
    [switch]$CheckOnly,
    [switch]$RefreshAnalytics,
    [switch]$SkipBrowser
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$failures = [System.Collections.Generic.List[string]]::new()
function Invoke-ProjectStep {
    param([string]$Name, [scriptblock]$Action)
    Write-Host "`n=== $Name ===" -ForegroundColor Cyan
    try { & $Action } catch {
        $failures.Add("${Name}: $($_.Exception.Message)")
        Write-Warning $failures[$failures.Count - 1]
    }
}
function Invoke-ProjectScript {
    param([string]$Name, [string[]]$ScriptArguments = @())
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot $Name) @ScriptArguments
    if ($LASTEXITCODE -ne 0) { throw "$Name failed (exit $LASTEXITCODE)." }
}
$lock = [System.Threading.Mutex]::new($false, 'Local\DEPIFlightProjectLauncher')
$ownsLock = $false
try {
    try { $ownsLock = $lock.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $ownsLock = $true }
    if (-not $ownsLock) { throw 'Another project launcher is already running. Wait for it to finish.' }
    if ($CheckOnly) {
        Invoke-ProjectStep 'Desktop paths' { Invoke-ProjectScript 'open_saved_workspaces.ps1' @('-CheckOnly') }
        Invoke-ProjectStep 'Saved backend dependencies' {
            foreach ($relative in @('outputs/talend_build/flight_reference_etl/flight_reference_etl_0_1.jar',
                'outputs/talend_build/lib/routines.jar', 'airflow/docker-compose.yml')) {
                if (-not (Test-Path -LiteralPath (Join-Path $projectRoot $relative) -PathType Leaf)) {
                    throw "Missing $relative"
                }
            }
            $docker = Get-Command docker -ErrorAction SilentlyContinue
            if (-not $docker -and -not (Test-Path -LiteralPath (Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin/docker.exe'))) {
                throw 'Docker CLI is missing.'
            }
            Write-Host 'Saved export, Compose file and Docker CLI exist. No applications were launched.'
        }
    } else {
        Invoke-ProjectStep 'Docker and backend services' { Invoke-ProjectScript 'resume_flight_project.ps1' }
        $backendReady = $failures.Count -eq 0
        if ($RefreshAnalytics -and $backendReady) {
            Invoke-ProjectStep 'Talend / Spark / analytics refresh' { Invoke-ProjectScript 'refresh_flight_analytics.ps1' }
        }
        # A failed tool must not prevent the other requested tools from opening.
        foreach ($tool in @('VSCode', 'Talend', 'PowerBI')) {
            Invoke-ProjectStep $tool { Invoke-ProjectScript 'open_saved_workspaces.ps1' @('-Tool', $tool) }
        }
        if (-not $SkipBrowser -and $backendReady) {
            Invoke-ProjectStep 'Project web interfaces' {
                foreach ($url in @('http://localhost:8090', 'http://localhost:8080',
                    'http://localhost:8081', 'http://localhost:9870')) { Start-Process $url }
            }
        }
        Write-Host "`nBackend log: $(Join-Path $projectRoot 'outputs/resume_flight_project.log')"
        Write-Host 'Talend Studio is the editor. Airflow runs the saved standalone export; no Studio Run is needed on each startup.'
        Write-Host 'Power BI opens its saved report. After new analytics are published, use Home > Refresh > Schema and data, then Save.'
    }
    if ($failures.Count) { throw ("Some steps failed:`n" + ($failures -join "`n")) }
    Write-Host 'PASS: requested launcher steps completed.' -ForegroundColor Green
} finally {
    if ($ownsLock) { $lock.ReleaseMutex() }
    $lock.Dispose()
}
