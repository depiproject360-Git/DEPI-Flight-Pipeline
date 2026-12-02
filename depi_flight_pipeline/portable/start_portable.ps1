[CmdletBinding()]
param([string]$ProjectName = 'depi-flight-pipeline', [switch]$NoBrowser, [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
if ($ProjectName -notmatch '^[a-z0-9][a-z0-9_-]*$') { throw 'Invalid Compose project name.' }
$bundle = $PSScriptRoot
$manifestPath = Join-Path $bundle 'manifest.json'
if (-not (Test-Path -LiteralPath $manifestPath)) { throw 'Extract the complete portable ZIP before starting.' }
$manifest = Get-Content -Raw -Encoding UTF8 -LiteralPath $manifestPath | ConvertFrom-Json
if ($manifest.format -ne 'depi-flight-portable' -or $manifest.version -ne 1) { throw 'Unsupported portable package.' }
$expectedKeys = @('airflow-postgres','hdfs-datanode','hdfs-namenode','hive-client-jars','hive-metastore-data','kafka-data')
if (@($manifest.volumes).Count -ne 6 -or @($manifest.volumes.key | Sort-Object -Unique).Count -ne 6) { throw 'Invalid volume inventory.' }
foreach ($volume in $manifest.volumes) {
    if ($volume.key -notin $expectedKeys -or $volume.archive -ne "volumes/$($volume.key).tar.gz") { throw 'Unexpected volume archive path.' }
}
$project = Join-Path $bundle 'project'
$composeRoot = Join-Path $project 'airflow'
$statePath = Join-Path $bundle 'portable_installation.json'
$runtimeCompose = Join-Path $composeRoot 'compose.portable.runtime.json'
$utf8 = New-Object System.Text.UTF8Encoding($false)
function Write-Json($Path, $Value) { [IO.File]::WriteAllText($Path, ($Value | ConvertTo-Json -Depth 100), $utf8) }
function Invoke-Docker([string[]]$Arguments) {
    & $script:docker @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Docker failed: $($Arguments -join ' ')" }
}
function Probe-Docker([string[]]$Arguments) {
    $previous = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $output = & $script:docker @Arguments 2>$null
        $script:probeExit = $LASTEXITCODE
        return $output
    } finally { $ErrorActionPreference = $previous }
}
function Get-PortableImage([string]$Name) {
    $json = Probe-Docker @('image','inspect',$Name)
    if ($script:probeExit -ne 0) { return $null }
    return (($json -join "`n") | ConvertFrom-Json)[0]
}
function Test-PortableImage($Actual, $Expected) {
    if (-not $Actual -or $Actual.Architecture -ne $Expected.architecture -or $Actual.Os -ne $Expected.os) { return $false }
    # RootFS DiffIDs and runtime configuration survive both Docker image stores;
    # an OCI index ID alone can differ from a classic-store configuration ID.
    if ((@($Actual.RootFS.Layers) -join "`n") -cne (@($Expected.layers) -join "`n")) { return $false }
    foreach ($field in @('User','WorkingDir','Env','Cmd','Entrypoint')) {
        $left = ConvertTo-Json -InputObject @($Actual.Config.$field) -Compress -Depth 10
        $right = ConvertTo-Json -InputObject @($Expected.config.$field) -Compress -Depth 10
        if ($left -cne $right) { return $false }
    }
    return $true
}
function Resolve-PackageFile([string]$Relative) {
    $resolved = [IO.Path]::GetFullPath((Join-Path $bundle $Relative))
    $prefix = [IO.Path]::GetFullPath($bundle).TrimEnd('\') + '\'
    if (-not $resolved.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) { throw 'Unsafe package path.' }
    return $resolved
}
function Verify-Package {
    Write-Host 'Checking the complete package (several GB); please wait...'
    foreach ($file in $manifest.files) {
        $path = Resolve-PackageFile $file.path
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Package file missing: $($file.path)" }
        if ((Get-Item -LiteralPath $path).Length -ne $file.bytes -or (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $file.sha256) {
            throw "Package verification failed: $($file.path). Extract a fresh copy of the ZIP."
        }
    }
    Write-Host 'PASS: all packaged file sizes and SHA-256 hashes.'
}
if ($CheckOnly) { Verify-Package; return }
$log = Join-Path $bundle 'portable_start.log'
Start-Transcript -Path $log -Append | Out-Null
try {
    $command = Get-Command docker -ErrorAction SilentlyContinue
    $script:docker = if ($command) { $command.Source } else { @((Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin/docker.exe'), (Join-Path $env:ProgramFiles 'Docker/Docker/resources/bin/docker.exe')) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1 }
    if (-not $script:docker) { throw 'Install Docker Desktop first. See README_FIRST.html.' }
    if (-not (Test-Path -LiteralPath $script:docker)) { throw 'Install Docker Desktop with the Linux/WSL 2 backend, then start again. See README_FIRST.html.' }
    Probe-Docker @('info','--format','{{.ServerVersion}}') | Out-Null
    if ($script:probeExit -ne 0) {
        $desktop = @((Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/Docker Desktop.exe'), (Join-Path $env:ProgramFiles 'Docker/Docker/Docker Desktop.exe')) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
        if (-not $desktop) { throw 'Start Docker Desktop and wait for the Linux engine, then retry.' }
        Start-Process -FilePath $desktop -WindowStyle Hidden
        $deadline = (Get-Date).AddMinutes(10)
        do {
            Start-Sleep -Seconds 5
            Probe-Docker @('info','--format','{{.ServerVersion}}') | Out-Null
            if ($script:probeExit -eq 0) { break }
        } while ((Get-Date) -lt $deadline)
        if ($script:probeExit -ne 0) { throw 'Docker did not become ready. Complete its first-time setup, then retry.' }
    }
    $engine = (& $script:docker info --format '{{json .}}' | ConvertFrom-Json)
    if ($engine.OSType -ne 'linux' -or $engine.Architecture -notin @('x86_64','amd64')) { throw 'This package needs a Linux x86_64 Docker engine.' }
    if ($engine.MemTotal -lt 7GB) { throw 'Assign at least 8 GB RAM to Docker/WSL before starting this stack.' }
    Invoke-Docker @('compose','version')
    $volumeNames = @($manifest.volumes | ForEach-Object { $ProjectName + '_' + $_.key })
    $existing = @(& $script:docker volume ls --format '{{.Name}}')
    $receipt = if (Test-Path -LiteralPath $statePath) { Get-Content -Raw -Encoding UTF8 -LiteralPath $statePath | ConvertFrom-Json } else { $null }
    $sameInstallation = $receipt -and $receipt.bundle_id -eq $manifest.bundle_id -and $receipt.engine_id -eq $engine.ID -and $receipt.project_name -eq $ProjectName
    if (-not $sameInstallation) {
        if (@($volumeNames | Where-Object { $_ -in $existing }).Count) { throw 'Existing project volumes found. Refusing to overwrite another installation. Use the original project launcher or a separate Docker engine/project name.' }
        Verify-Package
        $receipt = [pscustomobject]@{bundle_id=$manifest.bundle_id; engine_id=$engine.ID; project_name=$ProjectName; installation_id=[guid]::NewGuid().ToString('N'); restored=@(); completed=$false}
        # Load the exact recorded images. Do not silently replace conflicting image tags.
        foreach ($image in $manifest.images) {
            $local = Get-PortableImage $image.name
            if ($local -and -not (Test-PortableImage $local $image)) { throw "Conflicting image tag: $($image.name). Use a clean Docker engine rather than replacing an existing image." }
        }
        $missing = @($manifest.images | Where-Object { -not (Test-PortableImage (Get-PortableImage $_.name) $_) })
        if ($missing.Count) {
            Write-Host 'Loading saved Docker images. First launch can take several minutes; no download is required.'
            Invoke-Docker @('image','load','--input',(Resolve-PackageFile 'images/docker_images.tar.gz'))
        }
        foreach ($image in $manifest.images) {
            if (-not (Test-PortableImage (Get-PortableImage $image.name) $image)) { throw "Image identity mismatch: $($image.name)" }
        }
        Write-Json $statePath $receipt
    }
    foreach ($volume in $manifest.volumes) {
        $name = $ProjectName + '_' + $volume.key
        $exists = $name -in @(& $script:docker volume ls --format '{{.Name}}')
        if ($exists) {
            $info = (Invoke-Docker @('volume','inspect',$name) | ConvertFrom-Json)[0]
            if ($info.Labels.'depi.portable.installation' -ne $receipt.installation_id) { throw "Volume ownership mismatch: $name" }
        } elseif ($receipt.completed) { throw "Saved volume missing: $name. Restore a backup; no replacement data was created." }
        else { Invoke-Docker @('volume','create','--label',"depi.portable.installation=$($receipt.installation_id)",'--label',"com.docker.compose.project=$ProjectName",'--label',"com.docker.compose.volume=$($volume.key)",$name) | Out-Null }
        if ($volume.key -notin @($receipt.restored)) {
            Write-Host "Restoring saved data: $($volume.key)"
            if (@(& $script:docker ps -q --filter "volume=$name").Count) { throw "A running container is using $name. Refusing to restore live data." }
            Invoke-Docker @('run','--rm','--user','0','--entrypoint','bash','--mount',"type=volume,source=$name,target=/restore",'--mount',"type=bind,source=$bundle,target=/bundle,readonly",$manifest.helper_image,'-c',"tar -xzf /bundle/$($volume.archive) -C /restore")
            $receipt.restored = @($receipt.restored) + $volume.key
            Write-Json $statePath $receipt
        }
    }
    $receipt.completed = $true
    Write-Json $statePath $receipt
    # Rebase host paths while preserving the Desktop-saved report and model.
    $expression = Join-Path $project 'powerbi/FlightAnalytics.SemanticModel/definition/expressions.tmdl'
    $folder = (Join-Path $project 'outputs/analytics').Replace('\','/').TrimEnd('/') + '/'
    $text = [IO.File]::ReadAllText($expression)
    $quoted = '"' + $folder.Replace('"','""') + '"'
    $text = [regex]::Replace($text, '(?m)^(expression AnalyticsFolder\s*=\s*)"(?:[^"]|"")*"', [System.Text.RegularExpressions.MatchEvaluator]{ param($m) $m.Groups[1].Value + $quoted })
    [IO.File]::WriteAllText($expression,$text,$utf8)
    $previousProject = if ($receipt.PSObject.Properties.Name -contains 'project_path') { $receipt.project_path } else { $manifest.source_project_path }
    foreach ($item in @(Get-ChildItem -LiteralPath (Join-Path $project 'talend/process') -Filter '*.item')) {
        $content = [IO.File]::ReadAllText($item.FullName)
        $replacement = [System.Security.SecurityElement]::Escape($project.Replace('\','/'))
        foreach ($old in @($manifest.source_project_path,$previousProject)) {
            $content = $content.Replace([System.Security.SecurityElement]::Escape($old.Replace('\','/')), $replacement)
        }
        [IO.File]::WriteAllText($item.FullName,$content,$utf8)
    }
    $receipt | Add-Member -NotePropertyName project_path -NotePropertyValue $project -Force
    Write-Json $statePath $receipt
    # Compose JSON contains relative bind sources and no build/download directives.
    $config = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $composeRoot 'compose.portable.json') | ConvertFrom-Json
    $config.name = $ProjectName
    foreach ($v in $config.volumes.PSObject.Properties) { $v.Value.name = $ProjectName + '_' + $v.Name }
    $config.networks.default.name = $ProjectName + '-network'
    foreach ($service in $config.services.PSObject.Properties) {
        foreach ($mount in @($service.Value.volumes)) {
            if ($mount.type -eq 'bind') { $mount.source = [IO.Path]::GetFullPath((Join-Path $composeRoot $mount.source)) }
        }
    }
    Write-Json $runtimeCompose $config
    Invoke-Docker @('compose','-f',$runtimeCompose,'--project-directory',$composeRoot,'-p',$ProjectName,'config','--quiet')
    Invoke-Docker @('compose','-f',$runtimeCompose,'--project-directory',$composeRoot,'-p',$ProjectName,'up','-d','--no-build','--pull','never','--wait','--wait-timeout','1800')
    $health = Invoke-RestMethod 'http://localhost:8090/api/health' -TimeoutSec 15
    if ($health.database -ne 'ready') { throw 'The booking database is not ready.' }
    Write-Host 'READY - Bookings: http://localhost:8090 - Airflow: http://localhost:8080 (airflow / airflow)'
    if (-not $NoBrowser) { Start-Process 'http://localhost:8090' }
}
finally { Stop-Transcript | Out-Null }
