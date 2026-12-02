<#!
.SYNOPSIS
Prepare an isolated local workspace and optionally launch an existing Studio.
#>
[CmdletBinding()]
param(
    [string]$StudioExe,
    [string]$JdkHome,
    [switch]$PrepareOnly
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$repositoryRoot = Split-Path -Parent $projectRoot
$python = Join-Path $repositoryRoot '.venv/Scripts/python.exe'
$workspace = Join-Path $projectRoot 'outputs/talend_workspace'
$output = Join-Path $projectRoot 'outputs/studio_validation'
$archive = Join-Path $projectRoot 'talend/flight_reference_etl_import.zip'

if (-not $PrepareOnly) {
    if (-not $StudioExe -or -not (Test-Path -LiteralPath $StudioExe -PathType Leaf)) {
        throw 'Pass -StudioExe with the full path to your existing Talend Studio executable.'
    }
    if (-not $JdkHome) { throw 'Pass -JdkHome with a JDK supported by your exact Studio release.' }
    $java = Join-Path $JdkHome 'bin/java.exe'
    $javac = Join-Path $JdkHome 'bin/javac.exe'
    if (-not (Test-Path -LiteralPath $java -PathType Leaf) -or
        -not (Test-Path -LiteralPath $javac -PathType Leaf)) {
        throw 'JdkHome must contain bin/java.exe and bin/javac.exe; a JRE alone is insufficient.'
    }
    & $java -version
    if ($LASTEXITCODE -ne 0) { throw 'The selected Java runtime failed its version check.' }
}
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Create the repository .venv as documented in docs/local-setup.md first.'
}
& $python (Join-Path $projectRoot 'talend/build_talend_job.py')
if ($LASTEXITCODE -ne 0) { throw 'Talend import archive generation failed.' }
New-Item -ItemType Directory -Force -Path $workspace, $output | Out-Null
Write-Host "Import Items archive: $archive"
Write-Host "Context reference_dir: $($projectRoot.Replace('\','/'))/data"
Write-Host "Context output_dir: $($output.Replace('\','/'))"
Write-Host 'Expected: 4 accepted rows, 0 rejected; Run and Build Job still require Studio validation.'
if ($PrepareOnly) { return }

# These variables affect only this process and its child; no system settings change.
$previousJavaHome = $env:JAVA_HOME
$previousPath = $env:PATH
try {
    $env:JAVA_HOME = (Resolve-Path -LiteralPath $JdkHome).Path
    $env:PATH = "$(Join-Path $env:JAVA_HOME 'bin');$previousPath"
    $launchArguments = @('-vm', ('"{0}"' -f $java), '-data', ('"{0}"' -f $workspace))
    Start-Process -FilePath (Resolve-Path -LiteralPath $StudioExe).Path `
        -WorkingDirectory (Split-Path -Parent $StudioExe) `
        -ArgumentList $launchArguments -WindowStyle Hidden
    Write-Host 'Studio launch requested. Import the archive, Run, then Build Job using the guide.'
}
finally {
    $env:JAVA_HOME = $previousJavaHome
    $env:PATH = $previousPath
}
