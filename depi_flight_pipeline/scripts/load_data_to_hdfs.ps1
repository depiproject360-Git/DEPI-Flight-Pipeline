$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$composeDir = Join-Path $projectRoot 'airflow'
Push-Location $composeDir
try {
    docker compose exec namenode hdfs dfs -mkdir -p /data/flight_bookings
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the HDFS input directory.' }
    docker compose exec -T namenode hdfs dfs -mkdir -p /user/hive/warehouse
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Hive warehouse directory.' }
    docker compose exec -T namenode hdfs dfs -chown airflow /user/hive/warehouse
    if ($LASTEXITCODE -ne 0) { throw 'Could not assign the demo warehouse to its Airflow writer.' }
    Get-ChildItem (Join-Path $projectRoot 'data') -Filter '*.csv' | ForEach-Object {
        $containerPath = "/seed/$($_.Name)"
        docker compose exec namenode hdfs dfs -put -f $containerPath /data/flight_bookings/
        if ($LASTEXITCODE -ne 0) { throw "Could not upload $($_.Name) to HDFS." }
    }
    Write-Host 'CSV sample files are now in HDFS: /data/flight_bookings'
}
finally {
    Pop-Location
}
