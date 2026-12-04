[CmdletBinding()]
param(
    [ValidateSet('All','Docker','VSCode','PowerBI','Talend')][string]$Tool = 'All',
    [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$repositoryRoot = Split-Path -Parent $projectRoot
$configPath = Join-Path $projectRoot 'outputs/local_desktop_paths.json'
$config = if (Test-Path -LiteralPath $configPath) { Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json } else { $null }
$processes = @(Get-CimInstance Win32_Process)
function Get-DesktopExecutable {
    param([string]$Setting, [string[]]$Candidates)
    $configured = if ($config -and $config.PSObject.Properties[$Setting]) { $config.$Setting } else { $null }
    if ($configured) {
        if (-not (Test-Path -LiteralPath $configured -PathType Leaf)) { throw "Configured $Setting is missing: $configured" }
        return $configured
    }
    foreach ($candidate in $Candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate -PathType Leaf)) { return $candidate }
    }
    throw "Desktop executable not found. Set $Setting in outputs/local_desktop_paths.json."
}
if ($Tool -in @('All','Docker')) {
    $desktop = Get-DesktopExecutable 'docker_desktop_exe' @(
        (Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/Docker Desktop.exe'),
        (Join-Path $env:ProgramFiles 'Docker/Docker/Docker Desktop.exe'))
    if (-not $CheckOnly) { Start-Process -FilePath $desktop -WindowStyle Normal }
    Write-Host "Docker Desktop: $desktop"
}
if ($Tool -in @('All','VSCode')) {
    $codeCommand = Get-Command code -ErrorAction SilentlyContinue
    $code = Get-DesktopExecutable 'vscode_exe' @(
        $(if ($codeCommand) { $codeCommand.Source }),
        (Join-Path $env:LOCALAPPDATA 'Programs/Microsoft VS Code/Code.exe'),
        (Join-Path $env:ProgramFiles 'Microsoft VS Code/Code.exe'))
    $workspace = Join-Path $repositoryRoot 'DEPI Sessions/DEPI-Data-Engineering-Project.code-workspace'
    if (-not (Test-Path -LiteralPath $workspace)) { $workspace = $repositoryRoot }
    if (-not $CheckOnly) {
        if ([IO.Path]::GetExtension($code) -eq '.cmd') { & $code --reuse-window $workspace }
        else { Start-Process -FilePath $code -ArgumentList @('--reuse-window', ('"{0}"' -f $workspace)) -WindowStyle Normal }
    }
    Write-Host "VS Code workspace: $workspace"
}
if ($Tool -in @('All','PowerBI')) {
    $desktop = Get-DesktopExecutable 'powerbi_exe' @((Join-Path $env:ProgramFiles 'Microsoft Power BI Desktop/bin/PBIDesktop.exe'))
    $report = Join-Path $projectRoot 'powerbi/FlightAnalytics.pbip'
    if (-not (Test-Path -LiteralPath $desktop) -or -not (Test-Path -LiteralPath $report)) { throw 'Power BI Desktop or the saved PBIP is missing.' }
    $openReport = $processes | Where-Object {
        $_.Name -eq 'PBIDesktop.exe' -and
        ($_.CommandLine -like '*FlightAnalytics.pbip*' -or (Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue).MainWindowTitle -like '*FlightAnalytics*')
    }
    if (-not $CheckOnly -and -not $openReport) {
        Start-Process -FilePath $desktop -ArgumentList ('"{0}"' -f $report) -WindowStyle Normal
    }
    Write-Host "Power BI project: $report (an existing FlightAnalytics session is reused)"
}
if ($Tool -in @('All','Talend')) {
    if (-not $config) { throw 'Restore outputs/local_desktop_paths.json from the private backup to reopen the original Studio workspace.' }
    $javaw = Join-Path $config.jdk_home 'bin/javaw.exe'
    foreach ($path in @($config.studio_exe,$javaw,$config.studio_workspace)) {
        if (-not (Test-Path -LiteralPath $path)) { throw "Saved Talend dependency is missing: $path" }
    }
    $job = Join-Path $config.studio_workspace 'DEPI_FLIGHT_V03/process/flight_reference_etl_0.1.item'
    if (-not (Test-Path -LiteralPath $job)) { throw 'The editable DEPI_FLIGHT_V03 job is missing; refusing to open an empty workspace.' }
    $studioRunning = $processes | Where-Object {
        ($_.ExecutablePath -and $_.ExecutablePath.Replace('\','/') -eq $config.studio_exe.Replace('\','/')) -or
        ($_.Name -in @('java.exe','javaw.exe','TOS_ESB-win-x86_64.exe') -and
            $_.CommandLine -and $_.CommandLine.Replace('\','/') -like ('*' + $config.studio_workspace.Replace('\','/') + '*'))
    }
    if (-not $CheckOnly -and -not $studioRunning) {
        $oldJavaHome = $env:JAVA_HOME
        $oldPath = $env:PATH
        try {
            $env:JAVA_HOME = $config.jdk_home
            $env:PATH = "$(Join-Path $config.jdk_home 'bin');$oldPath"
            Start-Process -FilePath $config.studio_exe -WorkingDirectory (Split-Path -Parent $config.studio_exe) -ArgumentList @('-vm',('"{0}"' -f $javaw),'-data',('"{0}"' -f $config.studio_workspace)) -WindowStyle Normal
        } finally { $env:JAVA_HOME = $oldJavaHome; $env:PATH = $oldPath }
    }
    Write-Host "Talend workspace: $($config.studio_workspace)"
}
