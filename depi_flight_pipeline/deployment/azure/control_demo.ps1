param([ValidateSet('status','start','stop')][string]$Action = 'status')
$ErrorActionPreference = 'Stop'
$componentRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$repositoryRoot = Split-Path -Parent $componentRoot
$python = Join-Path $repositoryRoot '.local-validation/azure_cli/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'The isolated Azure CLI environment is missing. See deployment/azure/README.md.' }
& $python (Join-Path $PSScriptRoot 'control_demo.py') $Action
if ($LASTEXITCODE -ne 0) { throw "Azure demo $Action failed. Inspect the error above." }
