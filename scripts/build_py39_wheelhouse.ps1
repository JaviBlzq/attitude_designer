[CmdletBinding()]
param(
    [string]$Python = "python",
    [string]$Destination = "wheelhouse"
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$destinationPath = Join-Path $repoRoot $Destination

Push-Location $repoRoot
try {
    $version = & $Python -c "import platform; print(platform.python_version())"
    if (-not $version.StartsWith("3.9.")) {
        throw "Use CPython 3.9 to resolve the Windows x64 wheelhouse; found $version."
    }
    New-Item -ItemType Directory -Force -Path $destinationPath | Out-Null
    & $Python -m pip download `
        --only-binary=:all: `
        --implementation cp `
        --python-version 39 `
        --abi cp39 `
        --platform win_amd64 `
        --dest $destinationPath `
        -r requirements-py39.txt
    if ($LASTEXITCODE -ne 0) { throw "Wheelhouse download failed." }
    Write-Host "Python 3.9 / Windows x64 wheelhouse: $destinationPath"
}
finally {
    Pop-Location
}
