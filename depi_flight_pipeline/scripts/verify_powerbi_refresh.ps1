[CmdletBinding()]
param([ValidateRange(0,65535)][int]$Port = 0, [switch]$AllowNotReady)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$exports = Join-Path $projectRoot 'outputs/analytics'
$statusPath = Join-Path $projectRoot 'outputs/powerbi_refresh_status.json'
$status = [ordered]@{ checked_utc = [DateTime]::UtcNow.ToString('o'); status = 'not_verified' }
function Read-ModelRows {
    param($Connection, [string]$Query)
    $command = $Connection.CreateCommand()
    $command.CommandText = $Query
    $command.CommandTimeout = 20
    try {
        $reader = $command.ExecuteReader()
        try {
            while ($reader.Read()) {
                $row = [ordered]@{}
                for ($i=0; $i -lt $reader.FieldCount; $i++) {
                    $row[$reader.GetName($i).Trim([char[]]'[]')] = $reader.GetValue($i)
                }
                [pscustomobject]$row
            }
        } finally { $reader.Dispose() }
    } finally { $command.Dispose() }
}
try {
    $manifestPath = Join-Path $exports 'manifest.json'
    $before = (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    foreach ($table in $manifest.tables.PSObject.Properties) {
        if ($table.Name -notmatch '^(dim_[a-z_]+|fact_booking)$') { throw 'Unexpected analytics table name.' }
        $hash = (Get-FileHash -LiteralPath (Join-Path $exports ($table.Name + '.csv')) -Algorithm SHA256).Hash
        if ($hash -ne $table.Value.sha256) { throw "Analytics CSV checksum mismatch: $($table.Name). Wait for publication to finish." }
    }
    $gold = @(Import-Csv -LiteralPath (Join-Path $exports 'global_powerbi/global_gold.csv'))
    $runs = @($gold.run_id | Select-Object -Unique)
    if ($runs.Count -ne 1 -or $runs[0] -notmatch '^[a-z][a-z0-9_]{0,47}$') { throw 'Expected one validated global run.' }
    $evidence = Get-Content -LiteralPath (Join-Path $exports ('global_runs/' + $runs[0] + '/validation.json')) -Raw | ConvertFrom-Json
    if ($evidence.status -ne 'PASS') { throw 'The current global run has no PASS evidence.' }
    $expected = [ordered]@{
        Bookings = [long]$manifest.summary.bookings
        Cancelled = [long]$manifest.summary.cancelled
        Collected = [decimal]$manifest.summary.collected_egp
        InternationalBookings = @(Import-Csv -LiteralPath (Join-Path $exports 'international_booking_prepared.csv')).Count
        GlobalBookings = [long]$evidence.rows
        GlobalGroups = [long]$evidence.gold_groups
        GlobalCollected = [decimal]$evidence.actual.paid_minor / [decimal]100
        GlobalRefunded = [decimal]$evidence.actual.refund_minor / [decimal]100
        GlobalCancelled = [long]$evidence.expected.cancelled
        GlobalRoutes = [long]$evidence.actual.routes
        GlobalCountries = [long]$evidence.actual.origin_countries
        GlobalRun = [string]$runs[0]
    }
    $status.snapshot_id = $manifest.snapshot_id
    $status.expected = $expected
    Write-Host "Latest published snapshot: $($manifest.snapshot_id); operational bookings: $($expected.Bookings); global bookings: $($expected.GlobalBookings)"
    $goldBookings = [long]0; $goldPaid = [decimal]0; $goldRefunded = [decimal]0
    foreach ($row in $gold) {
        $goldBookings += [long]$row.bookings
        $goldPaid += [decimal]::Parse($row.collected_egp, [Globalization.CultureInfo]::InvariantCulture)
        $goldRefunded += [decimal]::Parse($row.refunded_egp, [Globalization.CultureInfo]::InvariantCulture)
    }
    if ($gold.Count -ne $expected.GlobalGroups -or $goldBookings -ne $expected.GlobalBookings -or
        $goldPaid -ne $expected.GlobalCollected -or $goldRefunded -ne $expected.GlobalRefunded) {
        throw 'The global CSV does not reconcile to its persisted validation evidence.'
    }
    $configPath = Join-Path $projectRoot 'outputs/local_desktop_paths.json'
    $config = if (Test-Path -LiteralPath $configPath) { Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json } else { $null }
    $desktop = if ($config -and $config.powerbi_exe) { $config.powerbi_exe } else { Join-Path $env:ProgramFiles 'Microsoft Power BI Desktop/bin/PBIDesktop.exe' }
    $client = Join-Path (Split-Path -Parent $desktop) 'Microsoft.PowerBI.AdomdClient.dll'
    [void][Reflection.Assembly]::LoadFrom($client)
    $ports = if ($Port) { @($Port) } else {
        @(Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Microsoft/Power BI Desktop/AnalysisServicesWorkspaces') -Recurse -Filter 'msmdsrv.port.txt' -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending | ForEach-Object { [int](Get-Content -LiteralPath $_.FullName -Encoding Unicode -Raw).Trim() } | Select-Object -Unique)
    }
    $query = @'
EVALUATE ROW(
"Bookings",COUNTROWS(fact_booking),
"Cancelled",SUM(fact_booking[cancelled_count]),
"Collected",SUM(fact_booking[collected_amount_egp]),
"InternationalBookings",CALCULATE(COUNTROWS(fact_booking),fact_booking[source_system]="international_reference"),
"GlobalBookings",SUM(global_gold[bookings]),
"GlobalGroups",COUNTROWS(global_gold),
"GlobalCollected",SUM(global_gold[collected_egp]),
"GlobalRefunded",SUM(global_gold[refunded_egp]),
"GlobalCancelled",CALCULATE(SUM(global_gold[bookings]),global_gold[booking_status]="Cancelled"),
"GlobalRoutes",DISTINCTCOUNT(global_gold[flight_id]),
"GlobalCountries",DISTINCTCOUNT(global_gold[origin_country]),
"GlobalRun",CONCATENATEX(VALUES(global_gold[run_id]),global_gold[run_id],","))
'@
    $models = @(); $connectionErrors = @()
    foreach ($candidatePort in $ports) {
        $connection = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$candidatePort;Connect Timeout=3;")
        try {
            $connection.Open()
            $catalogs = $connection.GetSchemaDataSet('DBSCHEMA_CATALOGS', $null)
            foreach ($catalog in $catalogs.Tables[0].Rows) {
                $model = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$candidatePort;Initial Catalog=$($catalog.CATALOG_NAME);Connect Timeout=3;")
                try {
                    $model.Open()
                    $folder = @(Read-ModelRows $model 'SELECT [Name],[Expression] FROM $SYSTEM.TMSCHEMA_EXPRESSIONS' | Where-Object Name -eq 'AnalyticsFolder')
                    if ($folder.Count -ne 1 -or $folder[0].Expression -notmatch '^"((?:[^"]|"")*)"') { continue }
                    $boundPath = [IO.Path]::GetFullPath($Matches[1].Replace('""','"')).TrimEnd([char[]]'\/')
                    if ($boundPath -ne [IO.Path]::GetFullPath($exports).TrimEnd([char[]]'\/')) { continue }
                    $actual = @(Read-ModelRows $model $query)
                    if ($actual.Count -ne 1) { throw 'Unexpected DAX result shape.' }
                    $models += [pscustomobject]@{ port=$candidatePort; catalog=$catalog.CATALOG_NAME; analytics_folder=$boundPath; actual=$actual[0] }
                } finally { $model.Dispose() }
            }
        } catch { $connectionErrors += "Port ${candidatePort}: $($_.Exception.Message)" }
        finally { $connection.Dispose() }
    }
    if ($models.Count -ne 1) { throw "Expected one open FlightAnalytics model bound to this project; found $($models.Count). Open the PBIP and retry (use -Port if multiple copies are open). $($connectionErrors -join ' ')" }
    $status.model = $models[0]
    foreach ($key in $expected.Keys) {
        if ($key -eq 'GlobalRun') { $equal = $models[0].actual.$key -eq $expected[$key] }
        else { $equal = [decimal]$models[0].actual.$key -eq [decimal]$expected[$key] }
        if (-not $equal) { throw "Power BI is behind the published snapshot: $key imported=$($models[0].actual.$key), expected=$($expected[$key]). Use Home > Refresh, then rerun this check." }
    }
    if ((Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash -ne $before) { throw 'The analytics snapshot changed during verification. Retry after publication finishes.' }
    $status.status = 'PASS'
    Write-Host 'PASS: the open Power BI model matches the latest operational and global exports.' -ForegroundColor Green
} catch {
    $status.status = 'not_verified'
    $status.error = $_.Exception.Message
    if ($AllowNotReady) { Write-Warning $_.Exception.Message } else { throw }
} finally {
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $statusPath) | Out-Null
    $status | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $statusPath -Encoding UTF8
}
