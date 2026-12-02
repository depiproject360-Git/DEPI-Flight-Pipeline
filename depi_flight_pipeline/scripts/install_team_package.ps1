[CmdletBinding()]
param([string]$Destination='D:\DEPI_Flight_Project',[switch]$VerifyOnly)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$metadata=Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $PSScriptRoot 'team_package.json')|ConvertFrom-Json
if($metadata.format -ne 'depi-flight-base-update-v1'){throw 'Unsupported team package.'}
$archives=@()
foreach($part in $metadata.archives){
    if([IO.Path]::GetFileName($part.name) -ne $part.name){throw 'Invalid archive filename.'}
    $path=Join-Path $PSScriptRoot $part.name
    if(-not(Test-Path -LiteralPath $path -PathType Leaf)){throw "Missing $($part.name). Put the BASE and UPDATE ZIPs beside INSTALL_PROJECT.cmd."}
    Write-Host "Checking $($part.name)..."
    if((Get-Item -LiteralPath $path).Length -ne $part.bytes -or (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $part.sha256){throw "Damaged archive: $($part.name). Copy it again."}
    $archives+=,$path
}
if($VerifyOnly){Write-Host 'PASS: base and update archive hashes.';return}
$Destination=[IO.Path]::GetFullPath($Destination)
if(Test-Path -LiteralPath $Destination){throw "Destination already exists: $Destination. Choose a NEW folder with -Destination. No existing installation was changed."}
$prefix=$Destination.TrimEnd('\')+'\'
New-Item -ItemType Directory -Path $Destination|Out-Null
foreach($path in $archives){
    Write-Host "Extracting $([IO.Path]::GetFileName($path))..."
    $archive=[IO.Compression.ZipFile]::OpenRead($path)
    try{
        foreach($entry in $archive.Entries){
            $relative=$entry.FullName.Replace('/','\')
            $target=[IO.Path]::GetFullPath((Join-Path $Destination $relative))
            if(-not $target.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)){throw 'Unsafe archive path.'}
            if($entry.FullName.EndsWith('/')){New-Item -ItemType Directory -Force -Path $target|Out-Null;continue}
            [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target))|Out-Null
            # Update files deliberately replace base files only inside this NEW installation.
            [IO.Compression.ZipFileExtensions]::ExtractToFile($entry,$target,$true)
        }
    }finally{$archive.Dispose()}
}
Write-Host 'Checking the complete installed manifest...'
& (Join-Path $Destination 'start_portable.ps1') -CheckOnly
Write-Host "INSTALLED: $Destination"
Write-Host 'Read README_FIRST.html, initialize Docker Desktop with WSL 2 Linux containers, then run START_PROJECT.cmd.'
